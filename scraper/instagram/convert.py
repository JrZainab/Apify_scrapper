"""Turns the actor's rows into the post shape the rest of the pipeline uses."""


def count(*values):
    """The first real number; None if the actor did not give one."""
    return next((v for v in values if isinstance(v, int) and v >= 0), None)


def usernames(people):
    return [p["username"] for p in people or [] if p.get("username")]


def to_post(row, account):
    if not row.get("code"):
        return {"error": row.get("error") or "the actor returned a row without a post"}

    code = row["code"]
    caption = (row.get("caption") or {}).get("text") or ""
    author = (row.get("user") or {}).get("username") or account
    is_video = row.get("media_type") == 2

    return {
        "id": code,
        "kind": "post",
        "input": account,
        "title": caption,
        "image": row.get("thumbnail_url"),
        # Instagram's own numbers; like_count and play_count can include Facebook
        "stats": {
            "like_count": count(row.get("ig_like_count"), row.get("like_count")),
            "comment_count": count(row.get("ig_comment_count"), row.get("comment_count")),
            "video_views": count(row.get("ig_play_count"), row.get("play_count")) if is_video else None,
            "shares": count(row.get("share_count")),
            "saves": count(row.get("save_count")),
        },
        "metadata": {
            "shortcode": code,
            "post_url": f"https://www.instagram.com/p/{code}/",
            "display_url": row.get("thumbnail_url"),
            "video_url": row.get("video_url"),
            "caption": caption,
            "taken_at": row.get("taken_at_date"),
            "owner_username": author,
            "is_video": is_video,
            "post_type": {1: "Image", 2: "Reel / Video", 8: "Carousel"}.get(row.get("media_type"), "Other"),
            "collaborators": [
                name for name in usernames(row.get("coauthor_producers")) if name != author
            ],
        },
    }


def convert(rows, actor_input):
    posts = [to_post(row, actor_input["username"]) for row in rows]
    since = actor_input.get("fromDate")

    dates = sorted(p["metadata"]["taken_at"] for p in posts if "error" not in p and p["metadata"]["taken_at"])
    if dates:
        reached = not since or dates[0][:10] < since or len(rows) < actor_input.get("maxPages", 0) * 12
        print(
            f"INSTAGRAM {actor_input['username']}: {len(dates)} posts, "
            f"{dates[0][:10]} to {dates[-1][:10]}"
            + ("" if reached else f"  WARNING: the oldest post is still after {since}; raise --max-pages")
        )

    # The actor has no date filter, and pinned posts can be old
    if since:
        posts = [
            p for p in posts
            if "error" in p or (p["metadata"]["taken_at"] or "") >= since
        ]

    return posts
