"""The rule that decides which posts are kept: useful and about Changan."""

import re

from .keywords import is_about_changan

# Only fields that contain text written by people are searched.
# URLs, IDs and author data are ignored (they caused false matches).
TEXT_FIELDS = (
    "title",
    "text",
    "caption",
    "attachedStoryText",
    "description",
    "linkTitle",
    "linkDescription",
    "imageDescriptions",
    "topComments",
    "imageText",
)

# A post with none of these has no words of its own
OWN_TEXT_FIELDS = ("title", "text", "caption", "attachedStoryText")


def extract_text(value):
    """Extract text from nested JSON values, skipping URL-like keys."""

    if isinstance(value, str):
        return value

    if isinstance(value, dict):
        return " ".join(
            extract_text(item)
            for key, item in value.items()
            if "url" not in str(key).lower()
        )

    if isinstance(value, list):
        return " ".join(extract_text(item) for item in value)

    return ""


def has_own_text(record):
    metadata = record.get("metadata")
    values = [record.get(field) for field in OWN_TEXT_FIELDS]

    if isinstance(metadata, dict):
        values.append(metadata.get("caption"))

    return any(isinstance(value, str) and value.strip() for value in values)


def searchable_text(record):
    parts = [extract_text(record.get(field)) for field in TEXT_FIELDS]

    metadata = record.get("metadata")
    if isinstance(metadata, dict):
        parts.append(extract_text(metadata.get("caption")))

    return " ".join(parts)


# Facebook's "Let's welcome our new members" posts, in English or Urdu
WELCOME_PATTERN = re.compile(
    r"welcome\s+(to\s+)?(all\s+)?(of\s+)?(our\s+|the\s+)?new\s+(group\s+)?members?\b"
    r"|نئے\s+(ممبران|ممبرز|ممبر|اراکین).{0,40}خوش\s*آمدید"
    r"|خوش\s*آمدید.{0,40}نئے\s+(ممبران|ممبرز|ممبر|اراکین)",
    re.IGNORECASE | re.DOTALL
)

# Writing read from a picture needs this many real words to mean something
MIN_PICTURE_WORDS = 3


def own_text(record):
    """The words the writer typed: caption or post text."""
    metadata = record.get("metadata")
    values = [record.get(field) for field in OWN_TEXT_FIELDS]

    if isinstance(metadata, dict):
        values.append(metadata.get("caption"))

    return " ".join(value for value in values if isinstance(value, str))


def readable_picture_text(value):
    """False for stray numbers and codes read from a picture."""
    if not isinstance(value, str):
        return False

    words = [
        word for word in (part.strip(".,:;!?()[]\"'-") for part in value.split())
        if len(word) > 1 and word.isalpha()
    ]

    return len(words) >= MIN_PICTURE_WORDS or is_about_changan(value)


def is_useful_record(record):
    """Something to read and understand, and not a welcome post."""
    text = own_text(record)

    if WELCOME_PATTERN.search(text):
        return False

    # Emojis or punctuation alone are not text
    if any(character.isalnum() for character in text):
        return True

    return readable_picture_text(record.get("imageText"))


def is_changan_record(record):
    """The same rule for every page and group: a Changan keyword must appear."""
    return is_about_changan(searchable_text(record))


