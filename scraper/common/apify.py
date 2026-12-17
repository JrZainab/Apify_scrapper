"""Runs one Apify actor and saves every post it returns."""

import json
import logging
import os
import time
from urllib.parse import quote

import requests
from dotenv import load_dotenv
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .. import settings
from ..utils import load_posts, save_json

load_dotenv(settings.ENV_FILE)

APIFY_TOKEN = os.getenv("APIFY_TOKEN")

INPUT_DIR = settings.get_path("PATHS", "INPUT_DIR")
LOGS_DIR = settings.get_path("PATHS", "LOGS_DIR")
LOG_PATH = LOGS_DIR / settings.config.get("PATHS", "LOG_FILE")

TERMINAL_STATUSES = ("SUCCEEDED", "FAILED", "TIMED-OUT", "ABORTED")

MAX_WAIT_SECONDS = 4 * 60 * 60
POLL_INTERVAL = 15


class PartialRunError(RuntimeError):
    """A run that did not succeed but still returned (paid for) some posts."""

    def __init__(self, message, records):
        super().__init__(message)
        self.records = records


def prepare():
    """Set up the log file and check the token before any run starts."""
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=LOG_PATH,
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        encoding="utf-8"
    )

    if not APIFY_TOKEN:
        raise ValueError("APIFY_TOKEN is missing in .env")


def create_session():
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {APIFY_TOKEN}"})

    # Retry dropped connections when reading. Starting a run (POST) is never
    # retried, so a run cannot be started and charged twice.
    retries = Retry(
        total=5,
        backoff_factor=2,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
    )
    session.mount("https://", HTTPAdapter(max_retries=retries))

    return session


def load_actor_input(platform, historic):
    option = "HISTORIC_INPUT_FILE" if historic else "INPUT_FILE"
    input_file = INPUT_DIR / settings.config.get(platform.upper(), option)

    if not input_file.exists():
        raise FileNotFoundError(f"Missing input file: {input_file.name}")

    with input_file.open("r", encoding="utf-8") as file:
        actor_input = json.load(file)

    if not isinstance(actor_input, dict):
        raise ValueError(f"{input_file.name} must contain a JSON object.")

    logging.info("%s input loaded from %s", platform, input_file.name)

    return actor_input


def start_actor(session, platform, actor_id, actor_input):
    if not actor_id:
        raise ValueError(f"{platform.upper()} Actor ID is missing in .env")

    response = session.post(
        f"https://api.apify.com/v2/acts/{quote(actor_id, safe='~')}/runs",
        json={k: v for k, v in actor_input.items() if k != "fromDate"}
             if platform == "instagram" else actor_input,
        timeout=120
    )
    response.raise_for_status()
    run_id = response.json()["data"]["id"]

    logging.info("%s Actor started successfully. Run ID: %s", platform, run_id)
    print(f"{platform.upper()} Actor started: {run_id}")

    return run_id


def fetch_dataset(session, dataset_id):
    records = []
    offset = 0
    limit = 1000

    while True:
        response = session.get(
            f"https://api.apify.com/v2/datasets/{dataset_id}/items",
            params={"format": "json", "clean": "true", "limit": limit, "offset": offset},
            timeout=180
        )
        response.raise_for_status()
        batch = response.json()

        if not isinstance(batch, list):
            raise ValueError("Apify dataset did not return a JSON list.")

        records.extend(batch)
        print(f"Downloaded {len(records)} records so far...")

        if len(batch) < limit:
            return records

        offset += limit


def wait_for_actor(session, platform, run_id):
    start_time = time.monotonic()

    while True:
        if time.monotonic() - start_time > MAX_WAIT_SECONDS:
            raise TimeoutError(f"{platform} Actor exceeded maximum waiting time.")

        response = session.get(
            f"https://api.apify.com/v2/actor-runs/{run_id}",
            timeout=60
        )
        response.raise_for_status()
        run_data = response.json()["data"]
        status = run_data["status"]

        print(f"{platform.upper()} status: {status}")
        logging.info("%s Actor status: %s", platform, status)

        if status in TERMINAL_STATUSES:
            break

        time.sleep(POLL_INTERVAL)

    dataset_id = run_data.get("defaultDatasetId")

    if status != "SUCCEEDED":
        message = f"{platform} Actor ended with status: {status}"
        records = fetch_dataset(session, dataset_id) if dataset_id else []

        if records:
            raise PartialRunError(message, records)

        raise RuntimeError(message)

    if not dataset_id:
        raise RuntimeError(f"{platform}: No dataset ID returned.")

    logging.info("%s Actor completed. Dataset ID: %s", platform, dataset_id)
    print(f"{platform.upper()} Dataset ID: {dataset_id}")

    return fetch_dataset(session, dataset_id)


def save_all_posts(platform, records, remove_duplicates):
    all_posts = settings.platform_file(platform, "ALL_POSTS")

    # The actor returns an error row for a group or profile it cannot read
    errors = [
        record for record in records
        if isinstance(record, dict) and (record.get("errorCode") or record.get("error"))
    ]
    records = [record for record in records if record not in errors]

    for record in errors:
        message = record.get("errorCode") or record.get("error")
        logging.error("%s returned an error row: %s", platform, message)
        print(f"{platform.upper()} actor error: {message}")

    if errors and not records:
        raise RuntimeError(f"{platform}: the actor returned only errors.")

    total_downloaded = len(records)
    records = remove_duplicates(records)
    duplicates = total_downloaded - len(records)

    # One file per platform, updated on every run: previous posts stay, and a
    # post fetched again replaces its older copy
    previous = load_posts(all_posts) if all_posts.exists() else []
    combined = remove_duplicates(records + previous)
    save_json(all_posts, combined)

    logging.info(
        "%s completed: Downloaded=%s, Duplicates=%s, Total=%s",
        platform, total_downloaded, duplicates, len(records)
    )

    print(f"\n{platform.upper()} COMPLETED")
    print(f"Duplicates removed: {duplicates}")
    print(f"Records in this run: {len(records)}")
    print(f"Records stored in total: {len(combined)}")
    print(f"All posts: {all_posts}")


def fetch(platform, actor_id, historic, remove_duplicates, inputs=None, convert=None):
    """Run the actor and save its posts. Returns (posts saved?, error or None).

    `inputs` is a list of actor inputs, one run each (default: the input file).
    `convert(rows, actor_input)` turns the actor's rows into stored posts.
    """
    session = create_session()
    records = []
    errors = []

    try:
        for actor_input in inputs or [load_actor_input(platform, historic)]:
            # One failed run must not lose the posts of the others
            try:
                try:
                    run_id = start_actor(session, platform, actor_id, actor_input)
                    rows = wait_for_actor(session, platform, run_id)
                except PartialRunError as error:
                    rows = error.records
                    errors.append(str(error))
                    logging.error("%s", error)
                    print(f"{error}. Keeping {len(rows)} posts it returned.")

                records += convert(rows, actor_input) if convert else rows

            except Exception as error:
                logging.exception("%s run failed.", platform)
                print(f"{platform.upper()} run failed: {error}")
                errors.append(str(error))

        if not records and errors:
            return False, "; ".join(errors)

        save_all_posts(platform, records, remove_duplicates)
        return True, "; ".join(errors) or None

    except Exception as error:
        logging.exception("%s fetch failed.", platform)
        print(f"{platform.upper()} fetch failed: {error}")
        return False, str(error)

    finally:
        session.close()
