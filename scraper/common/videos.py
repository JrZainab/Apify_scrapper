"""Saves the videos of one platform's filtered posts, so the frontend can play them.

Video links expire, so this runs with the pictures step, soon after fetch.
"""

import re

import requests

from .. import settings
from ..utils import load_posts, post_key
from .images import allowed_urls

MAX_VIDEO_BYTES = 200 * 1024 * 1024


def video_dir():
    return settings.resolve(settings.config.get("PATHS", "VIDEO_DIR", fallback="data/videos"))


def video_path(platform, post_id):
    """(file on disk, path stored in the database) for one post."""
    relative = f"{platform}/{re.sub(r'[^A-Za-z0-9_-]', '_', str(post_id))[:100]}.mp4"
    return video_dir() / relative, relative


def download(url, path):
    temporary = path.with_suffix(".tmp")
    size = 0

    try:
        with requests.get(url, timeout=120, stream=True) as response:
            response.raise_for_status()
            path.parent.mkdir(parents=True, exist_ok=True)

            with temporary.open("wb") as file:
                for number, chunk in enumerate(response.iter_content(1024 * 1024)):
                    # An MP4 file names its type in the first bytes
                    if number == 0 and chunk[4:8] != b"ftyp":
                        raise ValueError("The link did not return a video.")
                    size += len(chunk)
                    if size > MAX_VIDEO_BYTES:
                        raise ValueError("Video is too large.")
                    file.write(chunk)

        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def save_videos(platform, video_url, post_id):
    """`video_url(post)` and `post_id(post)` read the platform's fields."""
    if not settings.config.getboolean(platform.upper(), "DOWNLOAD_VIDEOS", fallback=False):
        return

    posts_file = settings.platform_file(platform, "FILTERED_POSTS")
    if not posts_file.exists():
        return

    saved = failed = 0

    for post in load_posts(posts_file):
        urls = allowed_urls([video_url(post)])
        path, _ = video_path(platform, post_id(post))

        if not urls or path.exists():
            continue

        try:
            download(urls[0], path)
            saved += 1
        except Exception as error:
            # One expired link must not stop the pipeline
            failed += 1
            print(f"Video not saved for {post_key(post)}: {type(error).__name__}")

    print(f"{platform.upper()} videos saved: {saved}, failed: {failed}")
