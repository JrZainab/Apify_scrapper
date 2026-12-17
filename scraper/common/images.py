"""Downloads pictures and reads the writing inside them (English and Urdu).

Reading needs the `easyocr` package. It reads written words only; it does not
describe what a photo shows.
"""

from urllib.parse import urlparse

import requests

from ..utils import load_json_object, save_json

# Pictures are only downloaded from Instagram and Facebook
ALLOWED_HOSTS = (".cdninstagram.com", ".fbcdn.net")
MAX_IMAGES_PER_POST = 3
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MIN_CONFIDENCE = 0.3


def allowed_urls(urls):
    """The safe, different addresses among a post's picture fields."""
    unique = []
    for url in urls:
        if not isinstance(url, str) or url in unique:
            continue

        parsed = urlparse(url)
        if parsed.scheme == "https" and (parsed.hostname or "").endswith(ALLOWED_HOSTS):
            unique.append(url)

    return unique[:MAX_IMAGES_PER_POST]


def download(url):
    with requests.get(url, timeout=60, stream=True) as response:
        response.raise_for_status()
        data = response.raw.read(MAX_IMAGE_BYTES + 1, decode_content=True)

    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError("Picture is too large.")

    return data


class ImageReader:
    """Loads the OCR model only when needed and remembers what it has read."""

    # One model for both platforms, so it is loaded only once
    reader = None

    def __init__(self, cache_file):
        self.cache_file = cache_file
        self.cache = load_json_object(cache_file)
        self.available = True
        self.failed = 0

    def _load(self):
        if self.reader is None and self.available:
            try:
                import easyocr

                print("Loading the picture reader (first run downloads its model)...")
                ImageReader.reader = easyocr.Reader(["ur", "en"], gpu=False, verbose=False)
            except Exception as error:
                # Not installed, broken install or failed model download
                self.available = False
                print(
                    "WARNING: pictures are not read "
                    f"({type(error).__name__}: {error}). "
                    "Run: pip install -r requirements.txt"
                )

        return self.reader

    def read(self, urls, key):
        """Return the writing found in a post's pictures, or an empty string."""
        if key in self.cache:
            return self.cache[key]

        reader = self._load() if urls else None

        if reader is None:
            return ""

        found = []
        complete = True

        for url in urls:
            try:
                lines = reader.readtext(download(url))
                found.extend(
                    text for _, text, confidence in lines
                    if confidence >= MIN_CONFIDENCE
                )
            except Exception as error:
                # Picture links expire; one bad picture must not stop the run.
                # An expired link never works again, so only other errors retry.
                status = getattr(getattr(error, "response", None), "status_code", None)
                if status not in (403, 404, 410):
                    complete = False
                self.failed += 1
                print(f"Could not read a picture of post {key}: {type(error).__name__}")

        text = " ".join(found).strip()

        # Remember the result only if every picture was read, so failures are retried
        if complete:
            self.cache[key] = text
            save_json(self.cache_file, self.cache)

        return text
