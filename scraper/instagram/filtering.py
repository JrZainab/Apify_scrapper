"""Keeps only Changan Instagram posts: data/instagram/filtered_posts.json."""

from ..common.filtering import filter_posts
from .posts import image_urls, remove_duplicates


def run():
    filter_posts("instagram", remove_duplicates, image_urls)
