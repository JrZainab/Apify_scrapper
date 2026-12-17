"""Saves the pictures of filtered Facebook posts in data/images/facebook/."""

from ..common.pictures import save_pictures
from ..common.videos import save_videos
from .posts import image_urls, post_id, video_url


def run():
    save_pictures("facebook", image_urls)
    save_videos("facebook", video_url, post_id)
