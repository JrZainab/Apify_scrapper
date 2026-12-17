"""Runs each step of main.py on the Instagram and Facebook code.

Modules are imported only when needed, so each step needs only its own packages.
"""

import importlib
import logging
from concurrent.futures import ThreadPoolExecutor

from . import settings


def module(platform, name):
    return importlib.import_module(f"scraper.{platform}.{name}")


def fetch(platforms=None, historic=False, since=None, max_pages=None):
    """Scrape the platforms at the same time. Returns those that failed."""
    from .common import apify

    platforms = list(platforms or settings.PLATFORMS)
    apify.prepare()

    mode = "historic" if historic else "daily"
    print(f"\nStarting {mode} scraping: {', '.join(platforms)}")

    steps = [module(platform, "fetch") for platform in platforms]
    with ThreadPoolExecutor(max_workers=len(steps)) as executor:
        # --since and --max-pages are for Instagram only
        extra = {"since": since, "max_pages": max_pages}
        results = dict(zip(platforms, executor.map(
            lambda pair: pair[1].run(historic, **(extra if pair[0] == "instagram" else {})),
            zip(platforms, steps),
        )))

    print(f"\n{'=' * 45}\nSCRAPING SUMMARY\n{'=' * 45}")
    for platform, (_, error) in results.items():
        print(f"{platform.upper()}: {'FAILED - ' + error if error else 'SUCCESS'}")

    failed = [platform for platform, (_, error) in results.items() if error]

    # Nothing new at all: stop. Otherwise carry on with what arrived.
    if not any(saved for saved, _ in results.values()):
        raise RuntimeError(f"Scraping failed. Check {apify.LOG_PATH}.")

    if failed:
        print("\nContinuing with the posts that were fetched.")
    else:
        logging.info("Scraping completed: %s", ", ".join(platforms))

    return failed


def filtering(platforms=None):
    for platform in platforms or settings.PLATFORMS:
        module(platform, "filtering").run()


def pictures(platforms=None):
    for platform in platforms or settings.PLATFORMS:
        module(platform, "pictures").run()


def sentiment(limit=None):
    """Facebook only: Instagram has no sentiment."""
    module("facebook", "sentiment").run(limit=limit)


def database(reset=False, platforms=None):
    """Instagram posts go to `meta_sources`, Facebook posts to `sentiment_analysis`."""
    from .common import database as warehouse
    from .common import sentiment_database

    if reset and platforms:
        raise ValueError("A reset replaces the whole tables; do not limit the platform.")

    # Every platform is read first, so a problem stops the step before any table changes
    built = {}
    for platform in platforms or settings.PLATFORMS:
        # A reset must never run with one platform's posts missing
        path = settings.platform_file(platform, "FILTERED_POSTS")
        if not path.exists() and not reset:
            print(f"WARNING: {path} not found. Skipping {platform}.")
            continue

        built[platform] = module(platform, "database").build_records()

    if not any(built.values()):
        warehouse.save([], reset=reset)  # stops with the usual "no valid posts" message

    savers = {"instagram": warehouse.save, "facebook": sentiment_database.save}
    for platform, records in built.items():
        if records:
            savers[platform](records, reset=reset)


def excel(platforms=None, since=None):
    """Instagram only: an Excel file of all fetched and the filtered posts, to read before saving."""
    if platforms and "instagram" not in platforms:
        print("The excel step is for Instagram only.")
        return

    module("instagram", "excel").run(since)
