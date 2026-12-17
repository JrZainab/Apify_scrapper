"""Scrapes Facebook and saves every post in data/facebook/all_posts.json.

The groups come from the table meta_sources_name; the input file supplies the
other settings, and its group list is used only if the table is empty.
"""

import os

from ..common import apify, sources
from .posts import remove_duplicates


def run(historic=False):
    """Returns (posts saved?, error or None)."""
    actor_input = apify.load_actor_input("facebook", historic)
    groups = sources.load_or_empty("facebook")

    if groups:
        actor_input["targets"] = [sources.facebook_url(g["source_key"]) for g in groups]
        print(f"FACEBOOK groups from the table: {len(groups)}")
    else:
        print("FACEBOOK: no groups in the table, using the input file.")

    return apify.fetch("facebook", os.getenv("FB_ACTOR_ID"), historic, remove_duplicates, [actor_input])
