"""Single place for configuration and file paths (config.ini + .env)."""

import configparser
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_FILE = BASE_DIR / "config.ini"
ENV_FILE = BASE_DIR / ".env"

PLATFORMS = ("instagram", "facebook")

config = configparser.ConfigParser()
if not config.read(CONFIG_FILE, encoding="utf-8"):
    raise FileNotFoundError(f"Config file not found: {CONFIG_FILE}")


def resolve(value):
    """Paths in config.ini are relative to the project folder unless absolute."""
    path = Path(value)
    return path if path.is_absolute() else BASE_DIR / path


def get_path(section, option):
    return resolve(config.get(section, option))


def platform_file(platform, option):
    """A file of one platform, from its [INSTAGRAM] or [FACEBOOK] section."""
    return get_path(platform.upper(), option)
