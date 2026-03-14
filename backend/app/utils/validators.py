"""
DevScope — Input Validators
Utility functions for validating and sanitizing user inputs.
"""

import re


# ── Pattern: alphanumeric + underscores + hyphens, 1-39 chars ──
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,39}$")


def validate_username(username: str) -> str:
    """
    Validate and sanitize a platform username.

    - Strips whitespace
    - Checks length (1-39 characters)
    - Allows alphanumeric, underscores, hyphens only
    - Returns the cleaned username

    Raises:
        ValueError: if the username is empty or contains invalid characters.
    """
    cleaned = username.strip()
    if not cleaned:
        raise ValueError("Username cannot be empty.")
    if not _USERNAME_RE.match(cleaned):
        raise ValueError(
            f"Invalid username '{cleaned}'. "
            "Only letters, digits, underscores, and hyphens are allowed (max 39 chars)."
        )
    return cleaned
