"""Small helpers for JSON files and text, used by both platforms."""

import json


def load_posts(path):
    """Read a JSON file that must contain a list of posts."""
    if not path.exists():
        raise FileNotFoundError(f"JSON file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        records = json.load(file)

    if not isinstance(records, list):
        raise ValueError(f"{path.name} must contain a JSON list.")

    return records


def save_json(path, data, indent=2):
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary = path.with_name(path.name + ".tmp")

    with temporary.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=indent)

    temporary.replace(path)


def unique_posts(records, post_id):
    """Keep the first copy of each post, identified by `post_id(record)`."""
    seen = set()
    unique = []

    for record in records:
        key = post_id(record) if isinstance(record, dict) else None

        if key is not None:
            if key in seen:
                continue
            seen.add(key)

        unique.append(record)

    return unique


def load_json_object(path):
    """Read a JSON object, or return an empty one if the file does not exist."""
    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def clean_text(value):
    """Return the text without <START>/<END> tags."""
    if not isinstance(value, str):
        return ""

    return value.replace("<START>", "").replace("<END>", "").strip()


def post_key(post):
    """One name per post, used to match saved pictures to posts."""
    return f"{post.get('platform')}:{post.get('postId') or post.get('id')}"
