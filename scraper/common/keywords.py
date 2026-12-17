"""Decides whether a post is about Changan, in English, Roman Urdu or Urdu."""

import re

# Brand and model names. A post with any of them counts as Changan.
CHANGAN_WORDS = [
    "changan",
    "chang'an",
    "chang’an",
    "chengan",
    # common misspellings seen in group posts
    "chagan",
    "changhan",
    "karwan",
    "alsvin",
    "oshan",
    "deepal",
    "avatr",
    "avatar",
    "اواٹر",
    "ایواٹر",
    "اواتار",
    "ایواتار",
    "چنگان",
    "چانگان",
    "چینگان",
    "السون",
    "السوین",
    "ایلسون",
    "ایلسوین",
    "اوشان",
    "ڈیپال",
    # Changan's pickup counts by its full name; "hunter" alone is too common
    "nevo hunter",
    "karvaan",
    "karvan",
    "lumin",
    "nevo",
    "m9",
    "نیوو ہنٹر",
    "کاروان",
    "لومن",
    "لیومن",
    "نیوو",
    "ایم 9",
]


def build_pattern(words):
    return re.compile(
        r"(?<!\w)(?:"
        + "|".join(re.escape(word) for word in words)
        + r")(?!\w)",
        re.IGNORECASE
    )


CHANGAN_PATTERN = build_pattern(CHANGAN_WORDS)


def is_about_changan(text):
    return bool(CHANGAN_PATTERN.search(text))
