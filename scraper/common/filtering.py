"""Writes one platform's filtered posts from all its fetched posts."""

from .. import settings
from ..utils import load_posts, save_json
from .images import ImageReader
from .rules import has_own_text, is_changan_record, is_useful_record


def filter_posts(platform, remove_duplicates, image_urls):
    input_file = settings.platform_file(platform, "ALL_POSTS")
    output_file = settings.platform_file(platform, "FILTERED_POSTS")

    print(f"\nFiltering {platform.upper()}...")

    if not input_file.exists():
        print(f"WARNING: {input_file} not found. Skipping.")
        return

    image_reader = ImageReader(settings.platform_file(platform, "IMAGE_TEXT_CACHE"))
    records = load_posts(input_file)
    unique = remove_duplicates(
        [record for record in records if isinstance(record, dict)]
    )

    filtered = []

    for record in unique:

        # No words in the post: read the writing in its picture
        if not has_own_text(record):
            key = f"{platform}:{record.get('postId') or record.get('id')}"
            image_text = image_reader.read(image_urls(record), key)
            if image_text:
                record["imageText"] = image_text

        if is_changan_record(record) and is_useful_record(record):
            # Tag each record with its platform for later steps
            record.setdefault("platform", platform)
            filtered.append(record)

    save_json(output_file, filtered)

    print(f"Total records: {len(records)}")
    print(f"Changan records: {len(filtered)}")
    print(f"Saved: {output_file}")
