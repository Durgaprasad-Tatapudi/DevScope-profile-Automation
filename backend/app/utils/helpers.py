"""
DevScope — Helper Utilities
General-purpose helper functions used across the application.
"""

from typing import Any
from urllib.parse import urlparse


def safe_get(data: Any, *keys: str, default: Any = None) -> Any:
    """
    Safely traverse nested dicts/lists by a chain of keys.

    Usage:
        safe_get(data, "user", "profile", "name", default="N/A")
    """
    current = data
    for key in keys:
        if isinstance(current, dict):
            current = current.get(key)
        elif isinstance(current, (list, tuple)) and isinstance(key, int):
            try:
                current = current[key]
            except IndexError:
                return default
        else:
            return default
        if current is None:
            return default
    return current


def extract_username_from_url(url: str) -> str:
    """
    Extract the trailing username segment from a platform URL.

    Examples:
        'https://leetcode.com/u/jane_dev/'  →  'jane_dev'
        'https://leetcode.com/jane_dev'     →  'jane_dev'
    """
    path = urlparse(url).path.strip("/")
    # Take the last non-empty segment
    segments = [s for s in path.split("/") if s]
    if not segments:
        raise ValueError(f"Could not extract username from URL: {url}")
    return segments[-1]
