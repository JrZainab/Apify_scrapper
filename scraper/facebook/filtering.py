"""Keeps only Changan Facebook posts: data/facebook/filtered_posts.json."""

from ..common.filtering import filter_posts
from .posts import image_urls, remove_duplicates


def run():
    filter_posts("facebook", remove_duplicates, image_urls)
