"""How a Facebook post is identified and where its pictures are."""

from ..common.images import allowed_urls
from ..utils import unique_posts


def post_id(record):
    return record.get("postId") or record.get("id")


def remove_duplicates(records):
    return unique_posts(records, post_id)


def image_urls(post):
    urls = [post.get("image")]

    if isinstance(post.get("imageUrls"), list):
        urls.extend(post["imageUrls"])

    urls.append(post.get("videoThumbnailUrl"))

    return allowed_urls(urls)


def video_url(post):
    return post.get("videoUrl")
