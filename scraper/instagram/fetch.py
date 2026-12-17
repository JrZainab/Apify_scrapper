"""Scrapes the Instagram accounts and saves every post in data/instagram/all_posts.json.

The actor (data-slayer/instagram-posts) reads one account per run.
"""

from .. import settings
from ..common import apify, sources
from .convert import convert
from .posts import remove_duplicates


def run(historic=False, since=None, max_pages=None):
    """Returns (posts saved?, error or None).

    `since` (YYYY-MM-DD) keeps only newer posts and reads up to `max_pages` pages
    per account (60 if not given), instead of the daily or historic input file.
    """
    options = apify.load_actor_input("instagram", historic)

    if since:
        options["fromDate"] = since
        options["maxPages"] = max_pages or 60
        print(f"INSTAGRAM: posts since {since}, up to {options['maxPages']} pages per account")
    elif max_pages:
        options["maxPages"] = max_pages
    accounts = [row["source_key"] for row in sources.load_or_empty("instagram")]

    if accounts:
        print(f"INSTAGRAM accounts from the table: {len(accounts)}")
    else:
        print("INSTAGRAM: no accounts in the table, using the input file.")
        accounts = options["accounts"]

    # Busy accounts read more pages each day; the rest use the default `maxPages`.
    # With --since, --max-pages or the historic file every account reads the same.
    per_account = {} if since or max_pages or historic else options.get("maxPagesPerAccount", {})

    inputs = [
        {
            "username": account,
            "maxPages": per_account.get(account, options["maxPages"]),
            "fromDate": options.get("fromDate"),
        }
        for account in accounts
    ]
    actor_id = settings.config.get("INSTAGRAM", "ACTOR_ID")

    return apify.fetch("instagram", actor_id, historic, remove_duplicates, inputs, convert)
