"""How an Instagram post is identified and where its pictures are."""

from ..common.images import allowed_urls
from ..utils import unique_posts


def post_id(record):
    # Instagram gives one post different ids depending on how it was
    # fetched; the shortcode in its address stays the same
    metadata = record.get("metadata")
    if isinstance(metadata, dict) and metadata.get("shortcode"):
        record["id"] = metadata["shortcode"]

    return record.get("id")


def remove_duplicates(records):
    return unique_posts(records, post_id)


def image_urls(post):
    metadata = post.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}

    return allowed_urls([post.get("image"), metadata.get("display_url")])


def video_url(post):
    return (post.get("metadata") or {}).get("video_url")


def video_id(post):
    return (post.get("metadata") or {}).get("shortcode") or post.get("id")
