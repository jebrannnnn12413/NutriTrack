"""Resolve local settings without exposing credentials."""

import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE = os.path.join(BASE_DIR, ".env")

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def read_env_file(path):
    """Read KEY=VALUE lines from a .env file into a dictionary."""
    values = {}
    try:
        with open(path, "r", encoding="utf-8") as file:
            for line in file:
                line = line.strip()
                if line == "" or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"').strip("'")
    except (FileNotFoundError, OSError, UnicodeDecodeError):
        return {}
    return values


def get_secret(name, default=""):
    """Find a secret or setting by name. Returns `default` if it is not set anywhere."""
    value = os.environ.get(name, "")
    if value != "":
        return value

    legacy = read_env_file(os.path.join(BASE_DIR, ".streamlit", "secrets.toml"))
    return legacy.get(name) or read_env_file(ENV_FILE).get(name) or default
