"""The columns shown to business users, worked out from one stored post."""

import json
import re
from datetime import datetime, timedelta, timezone

from .. import settings

PAKISTAN = timezone(timedelta(hours=5))


def load_labels():
    with settings.get_path("INSTAGRAM", "LABELS_FILE").open(encoding="utf-8") as file:
        return json.load(file)


def ai_labels():
    """Content theme per post link, from the Qwen step (empty if it has not run)."""
    from ..utils import load_posts
    from .ai_labels import OUTPUT_FILE

    if not OUTPUT_FILE.exists():
        return {}

    return {item["post_url"]: item for item in load_posts(OUTPUT_FILE)}


def first_match(rules, text, default):
    """The first label one of whose words appears in the caption."""
    for label, words in rules.items():
        if any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", text, re.IGNORECASE) for w in words):
            return label

    return default


def _topic(labels, text, post, ai):
    topic = first_match(labels["topics"], text, "Other")

    if topic == "Other":
        url = (post.get("metadata") or {}).get("post_url")
        topic = ((ai or {}).get(url) or {}).get("topic") or "Other"

    return topic


def report_fields(post, labels, ai=None):
    metadata = post.get("metadata") or {}
    stats = post.get("stats") or {}
    text = f"{metadata.get('caption') or post.get('title') or ''} {post.get('imageText') or ''}"

    owned = {
        name.strip().lower()
        for name in settings.config.get("INSTAGRAM", "OWNED_ACCOUNTS", fallback="").split(",")
        if name.strip()
    }
    collaborators = metadata.get("collaborators")
    if collaborators is None:  # posts saved by the previous actor
        collaborators = [
            c.get("username") if isinstance(c, dict) else c
            for c in metadata.get("coauthors") or []
        ]
    author = metadata.get("owner_username") or ""

    return {
        "post_type": metadata.get("post_type")
        or ("Reel / Video" if metadata.get("is_video") else "Image"),
        "owned_earned": "Owned" if owned & {n.lower() for n in [author, *collaborators] if n} else "Earned",
        "collaborator": ", ".join(c for c in collaborators if c)[:500] or "None",
        "campaign": None,  # no reliable source yet, left empty instead of guessed
        # Posts the word list could not place are given a topic by Qwen (ai_labels.run_topics)
        "topic": None,  # removed for now: left empty instead of guessed
        "content_theme": ((ai or {}).get(metadata.get("post_url")) or {}).get("content_theme"),
        "video_views": stats.get("video_views"),
        "shares": stats.get("shares"),
        "saves": stats.get("saves"),
    }


def report_row(post, labels, ai=None):
    """One row with the headings of the business report."""
    metadata = post.get("metadata") or {}
    stats = post.get("stats") or {}
    fields = report_fields(post, labels, ai)

    taken_at = metadata.get("taken_at")
    when = datetime.fromisoformat(taken_at.replace("Z", "+00:00")).astimezone(PAKISTAN) if taken_at else None

    engagement = [stats.get("like_count"), stats.get("comment_count"), fields["shares"], fields["saves"]]

    def shown(value):
        return "N/A" if value is None else value

    return {
        "Date Posted": when.strftime("%Y-%m-%d %H:%M") if when else "N/A",
        "Platform": "Instagram",
        "Campaign": shown(fields["campaign"]),
        "Owned / Earned": fields["owned_earned"],
        "Collaborator / Influencer": fields["collaborator"],
        "Post Type": fields["post_type"],
        "Topic": fields["topic"],
        "Content Theme": shown(fields["content_theme"]),
        "Post Link": metadata.get("post_url"),
        "Video Views": shown(fields["video_views"]),
        # Only the account owner can see these (Meta access needed)
        "Reach": "N/A",
        "Impressions": "N/A",
        "Likes": shown(stats.get("like_count")),
        "Comments": shown(stats.get("comment_count")),
        "Shares": shown(fields["shares"]),
        "Saves": shown(fields["saves"]),
        "Total Engagement": sum(v for v in engagement if v is not None),
        "Month": when.strftime("%B %Y") if when else "N/A",
        "Account": post.get("input"),
    }
