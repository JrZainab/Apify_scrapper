"""The MySQL table `meta_sources`, shared by both platforms.

Daily:       new posts are added and posts already there are updated.
First time:  `--reset-database` removes every row, then saves all stored posts.
Text is saved without <START>/<END> tags: those are used in the JSON files only.
Every row carries the paths of its saved pictures.
"""

import json
import re
import time
from datetime import datetime
from difflib import SequenceMatcher
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from .. import settings
from ..utils import clean_text, load_json_object, load_posts, post_key


def create_db_engine():
    db = settings.config["WAREHOUSE_MARKETING"]
    password = quote_plus(db["PASSWORD"].strip())

    return create_engine(
        f"mysql+pymysql://{db['USER'].strip()}:{password}"
        f"@{db['HOST'].strip()}/{db['DB'].strip()}"
    )

# ============================================================
# CREATE TABLE IF NOT EXISTS
# post_url is the unique key: same post_url = same post
# ============================================================

create_table_query = text("""
    CREATE TABLE IF NOT EXISTS meta_sources (
        id BIGINT AUTO_INCREMENT PRIMARY KEY,
        kind VARCHAR(50),
        input VARCHAR(255),
        title TEXT,
        image TEXT,
        like_count BIGINT DEFAULT 0,
        comment_count BIGINT DEFAULT 0,
        post_url VARCHAR(255) NOT NULL,
        taken_at DATETIME NULL,
        is_video TINYINT(1) DEFAULT 0,
        meta_source VARCHAR(50),
        sentiment VARCHAR(20),
        reasoning TEXT,
        image_paths TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_meta_sources_post_url (post_url)
    )
""")


# ============================================================
# INSERT QUERY
# New posts are added; a post_url already in the table is updated.
# ============================================================

insert_query = text("""
    INSERT INTO meta_sources (
        kind,
        input,
        title,
        image,
        like_count,
        comment_count,
        post_url,
        taken_at,
        is_video,
        meta_source,
        sentiment,
        reasoning,
        image_paths,
        video_views,
        shares,
        saves,
        post_type,
        owned_earned,
        collaborator,
        campaign,
        topic,
        content_theme,
        video_path
    )
    VALUES (
        :kind,
        :input,
        :title,
        :image,
        :like_count,
        :comment_count,
        :post_url,
        :taken_at,
        :is_video,
        :meta_source,
        :sentiment,
        :reasoning,
        :image_paths,
        :video_views,
        :shares,
        :saves,
        :post_type,
        :owned_earned,
        :collaborator,
        :campaign,
        :topic,
        :content_theme,
        :video_path
    )
    ON DUPLICATE KEY UPDATE
        input = COALESCE(VALUES(input), input),
        title = COALESCE(VALUES(title), title),
        image = COALESCE(VALUES(image), image),
        like_count = VALUES(like_count),
        comment_count = VALUES(comment_count),
        taken_at = COALESCE(VALUES(taken_at), taken_at),
        sentiment = COALESCE(VALUES(sentiment), sentiment),
        reasoning = COALESCE(VALUES(reasoning), reasoning),
        image_paths = COALESCE(VALUES(image_paths), image_paths),
        video_views = COALESCE(VALUES(video_views), video_views),
        shares = COALESCE(VALUES(shares), shares),
        saves = COALESCE(VALUES(saves), saves),
        post_type = COALESCE(VALUES(post_type), post_type),
        owned_earned = COALESCE(VALUES(owned_earned), owned_earned),
        collaborator = COALESCE(VALUES(collaborator), collaborator),
        campaign = COALESCE(VALUES(campaign), campaign),
        topic = COALESCE(VALUES(topic), topic),
        content_theme = COALESCE(VALUES(content_theme), content_theme),
        video_path = COALESCE(VALUES(video_path), video_path)
""")

# A newer post with the same caption takes over the row. Pictures, sentiment and
# reasoning are kept from the old row when the new post has none.
overwrite_query = text("""
    UPDATE meta_sources SET
        kind = :kind,
        input = COALESCE(:input, input),
        title = :title,
        image = COALESCE(:image, image),
        like_count = :like_count,
        comment_count = :comment_count,
        post_url = :post_url,
        taken_at = :taken_at,
        is_video = :is_video,
        sentiment = COALESCE(:sentiment, sentiment),
        reasoning = COALESCE(:reasoning, reasoning),
        image_paths = COALESCE(:image_paths, image_paths),
        video_views = COALESCE(:video_views, video_views),
        shares = COALESCE(:shares, shares),
        saves = COALESCE(:saves, saves),
        post_type = COALESCE(:post_type, post_type),
        owned_earned = COALESCE(:owned_earned, owned_earned),
        collaborator = COALESCE(:collaborator, collaborator),
        campaign = COALESCE(:campaign, campaign),
        topic = COALESCE(:topic, topic),
        content_theme = COALESCE(:content_theme, content_theme),
        video_path = COALESCE(:video_path, video_path)
    WHERE id = :row_id
""")

def ensure_unique_key(connection):
    """
    If meta_sources already existed from an older run
    without a unique key, migrate the existing structure.
    """

    has_key = connection.execute(text("""
        SELECT COUNT(*)
        FROM information_schema.statistics
        WHERE table_schema = DATABASE()
          AND table_name = 'meta_sources'
          AND index_name = 'uq_meta_sources_post_url'
    """)).scalar_one()

    if has_key:
        return

    print("Old table structure detected. Migrating...")

    # Remove old duplicates, keep the newest row
    deleted = connection.execute(text("""
        DELETE t1
        FROM meta_sources t1
        JOIN meta_sources t2
         ON t1.post_url = t2.post_url
         AND t1.id < t2.id
    """)).rowcount

    print(f"Removed {deleted} old duplicate rows.")

    # Remove rows without post_url
    deleted_null = connection.execute(text("""
        DELETE FROM meta_sources
        WHERE post_url IS NULL OR post_url = ''
    """)).rowcount

    if deleted_null:
        print(f"Removed {deleted_null} rows with no post_url.")

    connection.execute(text(
        "ALTER TABLE meta_sources MODIFY post_url VARCHAR(255) NOT NULL"
    ))

    connection.execute(text(
        "ALTER TABLE meta_sources "
        "ADD UNIQUE KEY uq_meta_sources_post_url (post_url)"
    ))

    # Check existing columns
    existing_cols = {
        row[0] for row in connection.execute(text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = DATABASE()
              AND table_name = 'meta_sources'
        """))
    }

    if "created_at" not in existing_cols:
        connection.execute(text(
            "ALTER TABLE meta_sources "
            "ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP"
        ))

    if "updated_at" not in existing_cols:
        connection.execute(text(
            "ALTER TABLE meta_sources ADD COLUMN updated_at TIMESTAMP "
            "DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"
        ))

    print("Migration complete.")

def ensure_new_columns(connection):
    """Add newer columns to a table created before they existed."""
    existing = {
        row[0].lower() for row in connection.execute(text("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = DATABASE()
              AND table_name = 'meta_sources'
        """))
    }

    for name, column_type in (
        ("sentiment", "VARCHAR(20)"),
        ("reasoning", "TEXT"),
        ("image_paths", "TEXT"),
        # Report columns, filled for Instagram only
        ("video_views", "BIGINT"),
        ("shares", "BIGINT"),
        ("saves", "BIGINT"),
        ("post_type", "VARCHAR(30)"),
        ("owned_earned", "VARCHAR(10)"),
        ("collaborator", "VARCHAR(500)"),
        ("campaign", "VARCHAR(255)"),
        ("topic", "VARCHAR(255)"),
        ("content_theme", "VARCHAR(255)"),
        ("video_path", "VARCHAR(255)"),
    ):
        if name not in existing:
            connection.execute(text(
                f"ALTER TABLE meta_sources ADD COLUMN {name} {column_type} NULL"
            ))
            print(f"Added column: {name}")


# Shorter texts, such as "AC problem", can come from different people
MIN_REPEAT_LENGTH = 30

# Facebook captions at least this alike (0 to 1) are one advert posted again.
# Lower values start merging different adverts written from one template
# (a front splitter and a key chain from the same seller score 0.89).
SIMILAR_CAPTION = 0.92


def text_key(title):
    """The words of a post, ignoring capitals, spacing, emojis and punctuation."""
    key = " ".join(re.findall(r"\w+", clean_text(title).casefold()))
    return key if len(key) >= MIN_REPEAT_LENGTH else None


def same_caption(first, second, source):
    """Facebook: nearly the same words. Other platforms reuse caption templates
    for different cars, so there the words must match exactly."""
    if first == second:
        return True

    if source != "facebook":
        return False

    return SequenceMatcher(None, first, second, autojunk=False).ratio() >= SIMILAR_CAPTION


def newer(record, other):
    return str(record["taken_at"] or "") > str(other["taken_at"] or "")


def merge_repeated_posts(records, existing):
    """One row per caption, compared within one platform. Pictures are not compared.

    `existing` holds the rows in the table (id, post_url, title, meta_source, taken_at).
    A post whose address is already saved is always kept, so that it gets updated.
    A newer post with the same caption as a saved row replaces that row;
    an older one is skipped. Of several new copies, the latest is saved.

    Returns (records to insert or update, [(row id, record that overwrites it)]).
    """
    saved = {row["post_url"]: row for row in existing}
    pool = [
        {"source": row["meta_source"], "words": text_key(row["title"]),
         "taken_at": row["taken_at"], "row": row, "record": None}
        for row in existing
    ]
    kept = {}          # post_url -> record
    overwrites = {}    # row id -> record
    replaced = set()   # old addresses of overwritten rows

    for record in sorted(
        records,
        key=lambda r: (r["post_url"] not in saved, str(r["taken_at"] or "")),
    ):
        url = record["post_url"]

        if url in saved:
            kept[url] = record
            continue

        words = text_key(record["title"])
        match = words and next(
            (entry for entry in pool
             if entry["source"] == record["meta_source"] and entry["words"]
             and same_caption(entry["words"], words, record["meta_source"])),
            None,
        )

        if not match:
            kept[url] = record
            if words:
                pool.append({"source": record["meta_source"], "words": words,
                             "taken_at": record["taken_at"], "row": None, "record": record})
            continue

        if not newer(record, match):
            continue

        if match["row"]:
            overwrites[match["row"]["id"]] = record
            replaced.add(match["row"]["post_url"])
        else:
            del kept[match["record"]["post_url"]]
            kept[url] = record
            match["record"] = record

        match.update(words=words, taken_at=record["taken_at"])

    # The old address must not be inserted again as a new row
    return (
        [record for url, record in kept.items() if url not in replaced],
        list(overwrites.items()),
    )


# The connection has timed out before: wait and try again
CONNECT_ATTEMPTS = 5
CONNECT_WAIT_SECONDS = 60


def wait_for_database(engine):
    for attempt in range(1, CONNECT_ATTEMPTS + 1):
        try:
            with engine.connect():
                return
        except OperationalError:
            if attempt == CONNECT_ATTEMPTS:
                raise
            print(
                f"Database not reachable (attempt {attempt} of {CONNECT_ATTEMPTS}). "
                f"Trying again in {CONNECT_WAIT_SECONDS} seconds."
            )
            time.sleep(CONNECT_WAIT_SECONDS)


REPORT_COLUMNS = (
    "video_views", "shares", "saves", "post_type", "owned_earned", "collaborator", "campaign", "topic", "content_theme", "video_path",
)


def build_records(platform, to_db_shape, row_fields):
    """Database rows from one platform's filtered posts.

    `to_db_shape(post)` gives every post the same fields. `row_fields(post_url,
    post, original)` returns the columns that differ between platforms.
    """
    posts = load_posts(settings.platform_file(platform, "FILTERED_POSTS"))
    pictures = load_json_object(settings.platform_file(platform, "IMAGE_INDEX"))

    # If the same post_url appears more than once, the LAST occurrence wins
    unique = {}
    skipped_no_url = skipped_invalid = 0

    for original in posts:

        if not isinstance(original, dict):
            skipped_invalid += 1
            continue

        post = to_db_shape(original)
        metadata = post.get("metadata") or {}

        if not isinstance(metadata, dict):
            skipped_invalid += 1
            continue

        post_url = metadata.get("post_url")
        post_url = post_url.strip() if isinstance(post_url, str) else ""

        if not post_url:
            skipped_no_url += 1
            continue

        unique[post_url] = (post, original)

    print(f"\n{platform.upper()} posts in JSON: {len(posts)}")
    print(f"Duplicates inside JSON: {len(posts) - skipped_no_url - skipped_invalid - len(unique)}")
    print(f"Skipped (no post_url): {skipped_no_url}, invalid: {skipped_invalid}")

    records = []

    for post_url, (post, original) in unique.items():
        metadata = post.get("metadata") or {}
        stats = post.get("stats") or {}

        if not isinstance(stats, dict):
            stats = {}

        # Caption or post text; for a picture-only post, the writing in the picture
        title = (
            clean_text(post.get("title"))
            or clean_text(metadata.get("caption"))
            or clean_text(post.get("imageText"))
        )

        # Convert ISO timestamp to MySQL DATETIME
        taken_at = metadata.get("taken_at")
        if taken_at:
            taken_at = datetime.fromisoformat(
                taken_at.replace("Z", "+00:00")
            ).replace(tzinfo=None)

        files = pictures.get(post_key(original))

        records.append({
            "kind": post.get("kind"),
            "title": title or None,
            "image": post.get("image"),
            "like_count": stats.get("like_count") or 0,
            "comment_count": stats.get("comment_count") or 0,
            "post_url": post_url,
            "taken_at": taken_at,
            "is_video": 1 if metadata.get("is_video") else 0,
            "meta_source": platform,
            "sentiment": None,
            "reasoning": None,
            "image_paths": json.dumps(files) if files else None,
            **dict.fromkeys(REPORT_COLUMNS),
            **row_fields(post_url, post, original),
        })

    return records


def save(prepared_records, reset=False):
    # Do not delete if no valid records are available
    if not prepared_records:
        raise ValueError(
            "No valid posts available for insertion. "
            "The database was not changed."
        )

    total_records = len(prepared_records)
    print(f"\nValidated records ready: {total_records}")

    engine = create_db_engine()
    wait_for_database(engine)

    # ============================================================
    # SAVE ROWS IN MYSQL
    # ============================================================

    with engine.begin() as connection:

        # Create table if it does not exist
        connection.execute(create_table_query)

        # Ensure unique key exists
        ensure_unique_key(connection)
        ensure_new_columns(connection)

        print("\nTable 'meta_sources' is ready.")

        if reset:
            # First-time load only. DELETE (unlike TRUNCATE) is undone if
            # anything below fails, so the old rows are kept.
            removed = connection.execute(
                text("DELETE FROM meta_sources")
            ).rowcount
            print(f"Reset: {removed} existing rows removed.")

        rows_before = connection.execute(
            text("SELECT COUNT(*) FROM meta_sources")
        ).scalar_one()

        existing = connection.execute(text(
            "SELECT id, post_url, title, meta_source, taken_at FROM meta_sources"
        )).mappings().all()
        unique, overwrites = merge_repeated_posts(
            prepared_records, [dict(row) for row in existing]
        )
        repeated = len(prepared_records) - len(unique) - len(overwrites)
        prepared_records = unique

        # All posts are saved together, in one transaction
        for row_id, record in overwrites:
            connection.execute(overwrite_query, {**record, "row_id": row_id})

        if prepared_records:
            connection.execute(insert_query, prepared_records)

        # Verify database count
        db_count = connection.execute(
            text("SELECT COUNT(*) FROM meta_sources")
        ).scalar_one()


    # ============================================================
    # FINAL SUMMARY
    # ============================================================

    print("\n========== DATABASE IMPORT SUMMARY ==========")

    print(f"Posts prepared:               {total_records}")
    print(f"Repeated posts skipped:       {repeated}")
    print(f"Rows overwritten by reposts:  {len(overwrites)}")
    print(f"Records saved or updated:     {len(prepared_records)}")
    print(f"New rows added:               {db_count - rows_before}")
    print(f"Posts already there:          {len(prepared_records) - (db_count - rows_before)}")
    print(f"Total rows in meta_sources:   {db_count}")

    print("\nDatabase saved successfully.")

    engine.dispose()
