"""Saves the pictures of one platform's filtered posts, so the frontend can show them.

Picture links from Instagram and Facebook expire, so run this soon after fetch.
Files go to IMAGE_DIR/<platform>/ and the database stores their relative paths.
"""

import re

from .. import settings
from ..utils import load_json_object, load_posts, post_key, save_json
from .images import download

IMAGE_DIR = settings.get_path("PATHS", "IMAGE_DIR")

SAVE_EVERY = 20


def extension(data):
    """File type from the content itself; None if it is not a picture."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"

    return None


def unique_urls(urls):
    """The same picture is often listed twice with a different signature."""
    seen = {}
    for url in urls:
        seen.setdefault(url.split("?")[0], url)

    return list(seen.values())


def save_picture(url, folder, name):
    data = download(url)
    file_type = extension(data)

    if file_type is None:
        raise ValueError("The link did not return a picture.")

    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.{file_type}"
    temporary = folder / f"{name}.tmp"
    temporary.write_bytes(data)
    temporary.replace(path)

    return path


def save_pictures(platform, image_urls):
    input_file = settings.platform_file(platform, "FILTERED_POSTS")
    index_file = settings.platform_file(platform, "IMAGE_INDEX")

    if not input_file.exists():
        print(f"WARNING: {input_file} not found. Skipping.")
        return

    index = load_json_object(index_file)
    saved = failed = 0

    for number, post in enumerate(load_posts(input_file), start=1):
        urls = unique_urls(image_urls(post))

        if not urls:
            continue

        key = post_key(post)
        files = index.get(key, [])

        # Already saved on an earlier run
        if len(files) >= len(urls) and all((IMAGE_DIR / f).exists() for f in files):
            continue

        # Only safe characters in file names
        post_id = re.sub(r"[^A-Za-z0-9_-]", "_", key.split(":", 1)[1])[:100]
        new_files = []

        for position, url in enumerate(urls, start=1):
            try:
                path = save_picture(url, IMAGE_DIR / platform, f"{post_id}_{position}")
                new_files.append(path.relative_to(IMAGE_DIR).as_posix())
                saved += 1
            except Exception as error:
                # One expired link must not stop the pipeline
                failed += 1
                print(f"Picture not saved for {key}: {type(error).__name__}")

        # Keep earlier files if the new attempt got fewer
        if new_files:
            index[key] = sorted(set(files) | set(new_files))

        if number % SAVE_EVERY == 0:
            save_json(index_file, index)

    save_json(index_file, index)

    print(f"\n{platform.upper()} pictures saved: {saved}, failed: {failed}")
