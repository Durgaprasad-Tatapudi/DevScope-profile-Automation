"""
DevScope — Request Models
Pydantic models for incoming API requests with cross-field validation.
"""

import re
from typing import Optional

from pydantic import BaseModel, model_validator

# ── URL pattern — must be a valid HTTP(S) URL ─────
_URL_REGEX = re.compile(
    r"^https?://"                # scheme
    r"(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}"  # domain
    r"(?:/[^\s]*)?$"             # optional path
)


def _validate_url(url: str, field_name: str) -> str:
    """Validate that a string is a well-formed HTTP(S) URL."""
    url = url.strip()
    if not _URL_REGEX.match(url):
        raise ValueError(
            f"{field_name} is not a valid URL. "
            "Expected format: https://platform.com/username"
        )
    return url


class ProfileRequest(BaseModel):
    """
    Request payload for developer profile analysis.

    At least one platform URL (leetcode_url or hackerrank_url) is required.
    """

    leetcode_url: Optional[str] = None
    hackerrank_url: Optional[str] = None

    # ── Cross-field validation ────────────────────
    @model_validator(mode="after")
    def at_least_one_platform(self) -> "ProfileRequest":
        """Ensure the caller provides at least one platform URL."""
        lc = self.leetcode_url
        hr = self.hackerrank_url

        if not lc and not hr:
            raise ValueError(
                "At least one platform URL must be provided "
                "(leetcode_url or hackerrank_url)."
            )

        # Validate URL format only for the fields that are present
        if lc:
            self.leetcode_url = _validate_url(lc, "leetcode_url")
        if hr:
            self.hackerrank_url = _validate_url(hr, "hackerrank_url")

        return self

    class Config:
        json_schema_extra = {
            "example": {
                "leetcode_url": "https://leetcode.com/jane_dev",
                "hackerrank_url": "https://www.hackerrank.com/jane_dev",
            }
        }
