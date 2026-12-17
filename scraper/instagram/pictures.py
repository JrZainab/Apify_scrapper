"""Saves the pictures of filtered Instagram posts in data/images/instagram/."""

from ..common.pictures import save_pictures
from ..common.videos import save_videos
from .posts import image_urls, video_id, video_url


def run():
    save_pictures("instagram", image_urls)
    save_videos("instagram", video_url, video_id)
