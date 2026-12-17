"""Single entry point of the project.

    python main.py                    daily: fetch -> filter -> pictures ->
                                      sentiment -> database (adds and updates)
    python main.py --historic --reset-database
                                      first time: old posts, replace the table
    python main.py filter sentiment   run chosen steps, in the order given
    python main.py filter sentiment --limit 20
    python main.py fetch filter excel --platform instagram --since 2026-11-14
                                      Instagram from a date, Excel to review, no database
"""

import argparse
import sys
from datetime import datetime

from scraper import pipeline

# step name -> (function in scraper/pipeline.py, description)
STEPS = {
    "fetch": (pipeline.fetch, "scrape Instagram and Facebook with Apify"),
    "filter": (pipeline.filtering, "keep only Changan posts"),
    "pictures": (pipeline.pictures, "save the pictures of Changan posts on disk"),
    "sentiment": (pipeline.sentiment, "Qwen: sentiment and reasoning, Facebook only"),
    "database": (pipeline.database, "save to MySQL: add new posts, update existing"),
    "excel": (pipeline.excel, "Instagram: Excel file of fetched and filtered posts, to review"),
}

DAILY_STEPS = ["fetch", "filter", "pictures", "sentiment", "database"]


def parse_args():
    step_list = "\n".join(f"  {name:<10} {info[1]}" for name, info in STEPS.items())
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog=f"steps:\n{step_list}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "steps", nargs="*", metavar="step",
        help=f"steps to run (default: {' '.join(DAILY_STEPS)})",
    )
    parser.add_argument(
        "--historic", action="store_true",
        help="fetch: use the historic input files instead of the daily ones",
    )
    parser.add_argument(
        "--platform", choices=["instagram", "facebook"],
        help="only this platform (default: both)",
    )
    parser.add_argument(
        "--since", metavar="YYYY-MM-DD",
        help="Instagram fetch and excel: only posts from this date",
    )
    parser.add_argument(
        "--max-pages", type=int, metavar="N",
        help="Instagram fetch: pages per account, 12 posts each (default 60 with --since)",
    )
    parser.add_argument(
        "--limit", type=int,
        help="sentiment: analyse at most this many new posts",
    )
    parser.add_argument(
        "--reset-database", action="store_true",
        help="database: FIRST TIME ONLY, remove all rows before saving",
    )
    # A shortened flag must never trigger the reset
    parser.allow_abbrev = False
    args = parser.parse_args()

    unknown = [step for step in args.steps if step not in STEPS]
    if unknown:
        parser.error(f"unknown step(s): {', '.join(unknown)}")

    steps = args.steps or DAILY_STEPS
    if args.historic and "fetch" not in steps:
        parser.error("--historic needs the fetch step")
    if args.platform == "instagram" and args.steps and set(steps) == {"sentiment"}:
        parser.error("Instagram has no sentiment")
    if args.platform and args.reset_database:
        parser.error("--reset-database replaces the whole table; remove --platform")
    if (args.since or args.max_pages) and not {"fetch", "excel"} & set(steps):
        parser.error("--since and --max-pages need the fetch or excel step")
    if args.since:
        try:
            datetime.strptime(args.since, "%Y-%m-%d")
        except ValueError:
            parser.error("--since must look like 2026-11-14")
    if args.limit is not None and ("sentiment" not in steps or args.limit < 1):
        parser.error("--limit needs the sentiment step and a number above 0")

    if args.reset_database and "database" not in steps:
        parser.error("--reset-database needs the database step")

    return args


def main():
    args = parse_args()
    steps = args.steps or DAILY_STEPS
    if args.platform == "instagram":
        steps = [step for step in steps if step != "sentiment"]
    options = {
        "fetch": {
            "platforms": [args.platform] if args.platform else None,
            "historic": args.historic,
            "since": args.since,
            "max_pages": args.max_pages,
        },
        "excel": {
            "platforms": [args.platform] if args.platform else None,
            "since": args.since,
        },
        "sentiment": {"limit": args.limit},
        "filter": {"platforms": [args.platform] if args.platform else None},
        "pictures": {"platforms": [args.platform] if args.platform else None},
        "database": {
            "reset": args.reset_database,
            "platforms": [args.platform] if args.platform else None,
        },
    }

    failed = []

    for step in steps:
        print(f"\n========== {step.upper()} ==========")
        # A step returns the names of anything that failed without stopping it
        failed += STEPS[step][0](**options.get(step, {})) or []

    print(f"\nCompleted: {', '.join(steps)}")

    if failed:
        print(f"WARNING: fetching failed for: {', '.join(failed)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
