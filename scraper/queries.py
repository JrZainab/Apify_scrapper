"""Every SQL query for the source names and the Facebook sentiment tables, in one place.

routes.py and the pipeline call the functions at the bottom; they contain no SQL.

Tables
  sentiment_analysis_name   Facebook groups: source_key (the group number) and name
  sentiment_analysis        Facebook posts with their sentiment and reasoning
  meta_sources_name         Instagram accounts: source_key (the username) and name
  meta_sources              Instagram posts (and an older copy of the Facebook posts)
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import text

from .common.database import create_db_engine

# ============================================================
# TABLES
# ============================================================

CREATE_SENTIMENT_NAME = text("""
    CREATE TABLE IF NOT EXISTS sentiment_analysis_name (
        id INT AUTO_INCREMENT PRIMARY KEY,
        source_key VARCHAR(255) NOT NULL,
        name VARCHAR(255) NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE KEY uq_sentiment_analysis_name_source_key (source_key)
    ) DEFAULT CHARSET = utf8mb4
""")

CREATE_SENTIMENT = text("""
    CREATE TABLE IF NOT EXISTS sentiment_analysis (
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
        meta_source VARCHAR(50) DEFAULT 'facebook',
        sentiment VARCHAR(20),
        reasoning TEXT,
        image_paths TEXT,
        video_path VARCHAR(255),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
        UNIQUE KEY uq_sentiment_analysis_post_url (post_url)
    ) DEFAULT CHARSET = utf8mb4
""")

# ============================================================
# SAVING FACEBOOK POSTS
# ============================================================

# The columns a record must carry; `post_url` is the unique key
SENTIMENT_COLUMNS = (
    "kind", "input", "title", "image", "like_count", "comment_count", "post_url",
    "taken_at", "is_video", "meta_source", "sentiment", "reasoning", "image_paths",
    "video_path",
)

# Kept from the old row when the new post has none
_KEEP_OLD = ("input", "title", "image", "taken_at", "sentiment", "reasoning",
             "image_paths", "video_path")

INSERT_SENTIMENT = text(f"""
    INSERT INTO sentiment_analysis ({", ".join(SENTIMENT_COLUMNS)})
    VALUES ({", ".join(":" + column for column in SENTIMENT_COLUMNS)})
    ON DUPLICATE KEY UPDATE
        {", ".join(f"{c} = COALESCE(VALUES({c}), {c})" for c in _KEEP_OLD)},
        like_count = VALUES(like_count),
        comment_count = VALUES(comment_count)
""")

# A newer post with the same caption takes over the row of the older one
OVERWRITE_SENTIMENT = text(f"""
    UPDATE sentiment_analysis SET
        kind = :kind,
        title = :title,
        like_count = :like_count,
        comment_count = :comment_count,
        post_url = :post_url,
        taken_at = :taken_at,
        is_video = :is_video,
        {", ".join(f"{c} = COALESCE(:{c}, {c})" for c in _KEEP_OLD if c not in ("title", "taken_at"))}
    WHERE id = :row_id
""")

SENTIMENT_EXISTING = text(
    "SELECT id, post_url, title, meta_source, taken_at FROM sentiment_analysis"
)
SENTIMENT_COUNT = text("SELECT COUNT(*) FROM sentiment_analysis")
SENTIMENT_DELETE_ALL = text("DELETE FROM sentiment_analysis")

# ============================================================
# READING (used by the API and the fetch step)
# ============================================================

FACEBOOK_SOURCES = (
    "SELECT 'facebook' AS platform, source_key, name "
    "FROM sentiment_analysis_name ORDER BY id"
)
INSTAGRAM_SOURCES = (
    "SELECT platform, source_key, name FROM meta_sources_name "
    "WHERE platform = 'instagram' ORDER BY id"
)

FACEBOOK_SENTIMENT = """
    SELECT id, kind, input AS name, title, image, like_count, comment_count, post_url,
           taken_at, is_video, sentiment, reasoning, image_paths, video_path
    FROM sentiment_analysis
    WHERE (:sentiment IS NULL OR sentiment = :sentiment)
      AND (:name IS NULL OR input = :name)
    ORDER BY taken_at DESC, id DESC
"""


def _plain(value):
    """JSON-friendly values: dates as text, decimals as numbers."""
    if isinstance(value, (datetime, date)):
        return value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def fetch_all(query, params=None):
    """Run a SELECT and return its rows as a list of dictionaries."""
    engine = create_db_engine()
    try:
        with engine.connect() as connection:
            rows = connection.execute(text(query), params or {}).mappings().all()
    finally:
        engine.dispose()

    return [{key: _plain(value) for key, value in row.items()} for row in rows]


def source_rows(platform=None):
    """[{"platform", "source_key", "name"}]: the Facebook groups and/or Instagram accounts."""
    if platform == "facebook":
        return fetch_all(FACEBOOK_SOURCES)
    if platform == "instagram":
        return fetch_all(INSTAGRAM_SOURCES)

    return fetch_all(INSTAGRAM_SOURCES) + fetch_all(FACEBOOK_SOURCES)


def facebook_sentiment(sentiment=None, name=None):
    """Facebook posts with their sentiment, newest first. Optional filters."""
    return fetch_all(FACEBOOK_SENTIMENT, {"sentiment": sentiment, "name": name})
