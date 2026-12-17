"""Turns filtered Facebook posts and their sentiment into database rows."""

from .. import settings
from ..common import sources
from ..common.database import build_records as build
from ..common.videos import video_path
from ..utils import load_posts
from .posts import post_id


def first_value(post, *names):
    """The first field that exists; the Facebook actor has renamed fields."""
    for name in names:
        if post.get(name) is not None:
            return post[name]

    return None


def facebook_url(post):
    """One address per Facebook post: the two actors write the link differently."""
    number = post_id(post)

    if post.get("groupId") and number:
        return f"https://www.facebook.com/groups/{post['groupId']}/posts/{number}/"

    return post.get("url")


def to_db_shape(post):
    """Give a Facebook post the fields the database needs."""
    parts = [post.get("text"), post.get("attachedStoryText")]

    return {
        "kind": "post",
        "input": first_value(post, "inputUrl", "input", "groupUrl"),
        "title": "\n\n".join(part for part in parts if part),
        "image": (post.get("imageUrls") or [None])[0],
        "imageText": post.get("imageText"),
        "stats": {
            "like_count": first_value(post, "reactionCount", "reactionsCount"),
            "comment_count": first_value(post, "commentCount", "commentsCount"),
        },
        "metadata": {
            "post_url": post.get("url"),
            "taken_at": first_value(post, "date", "time"),
            "is_video": first_value(post, "mediaType", "postType") in ("video", "reel"),
        },
    }


def build_records():
    posts = load_posts(settings.platform_file("facebook", "FILTERED_POSTS"))

    # Stops here, before touching the table, if sentiment has not been run
    sentiments = {
        item["url"].strip(): item
        for item in (
            load_posts(settings.platform_file("facebook", "SENTIMENT_RESULTS"))
            if posts else []
        )
        if item.get("url")
    }

    table_names = sources.names("facebook")

    def row_fields(post_url, post, original):
        result = sentiments.get(post_url, {})
        file, relative = video_path("facebook", post_id(original))

        return {
            # The name in the table meta_sources_name; else the group's own name
            "input": (
                table_names.get(str(original.get("groupId")))
                or original.get("groupName")
                or original.get("groupTitle")
                or settings.config.get("FACEBOOK", "SOURCE_NAME")
            ),
            # Rows are stored under one fixed form of the address
            "post_url": facebook_url(original),
            "sentiment": result.get("sentiment"),
            "reasoning": result.get("reasoning"),
            "video_path": relative if file.exists() else None,
        }

    records = build("facebook", to_db_shape, row_fields)

    not_analysed = sum(record["reasoning"] is None for record in records)
    if not_analysed:
        print(f"WARNING: {not_analysed} posts have no sentiment yet.")

    return records
