"""Turns filtered Instagram posts into database rows. No sentiment."""

from .. import settings
from ..common import sources
from ..common.database import build_records as build
from .report import ai_labels, load_labels, report_fields
from ..common.videos import video_path
from .posts import video_id


def row_fields(post_url, post, original, table_names=None):
    """The page name for the `input` column, never a web address.

    The name in the table meta_sources_name is used when the account is listed.
    """
    name = post.get("input")
    if not name or str(name).startswith("http"):
        name = settings.config.get("INSTAGRAM", "SOURCE_NAME")
    name = (table_names or {}).get(name, name)

    file, relative = video_path("instagram", video_id(original))

    return {
        "input": name,
        "video_path": relative if file.exists() else None,
        **report_fields(original, load_labels(), ai_labels()),
    }


def build_records():
    # Instagram posts already have the fields the database needs
    table_names = sources.names("instagram")

    return build(
        "instagram", lambda post: post,
        lambda post_url, post, original: row_fields(post_url, post, original, table_names),
    )
