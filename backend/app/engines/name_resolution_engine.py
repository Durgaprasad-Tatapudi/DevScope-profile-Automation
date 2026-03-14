"""
DevScope — Name Resolution Engine
Determines the final candidate display name from platform profile data.

Priority order:
  1. Platform display names (LeetCode preferred, with similarity matching)
  2. Fallback to "Unknown Candidate"
"""

from typing import Optional


def resolve_candidate_name(
    leetcode_data: Optional[dict],
    hackerrank_data: Optional[dict],
) -> str:
    """
    Resolve the best candidate display name from available platform data.

    Args:
        leetcode_data: Normalized LeetCode profile dict (may contain ``profile_display_name``).
        hackerrank_data: Normalized HackerRank profile dict (may contain ``profile_display_name``).

    Returns:
        A non-empty display name string. Never returns ``None`` or ``""``.
    """

    # 1. Extract platform display names safely
    lc_name = _safe_display_name(leetcode_data)
    hr_name = _safe_display_name(hackerrank_data)

    # 2. Both platforms have a name
    if lc_name and hr_name:
        norm_lc = _normalize(lc_name)
        norm_hr = _normalize(hr_name)

        # Identical after normalization → use LeetCode original
        if norm_lc == norm_hr:
            return lc_name

        # One contains the other → pick the longer (more complete) original
        if norm_lc in norm_hr or norm_hr in norm_lc:
            return lc_name if len(lc_name) >= len(hr_name) else hr_name

        # Clearly different → LeetCode priority
        return lc_name

    # 3. Only one platform has a name
    if lc_name:
        return lc_name

    if hr_name:
        return hr_name

    # 4. Nothing available
    return "Unknown Candidate"


# ── Private Helpers ───────────────────────────────


def _safe_display_name(platform_data: Optional[dict]) -> str:
    """Extract ``profile_display_name`` from a platform dict, or return ``""``."""
    if not platform_data or not isinstance(platform_data, dict):
        return ""
    name = platform_data.get("profile_display_name", "")
    return name.strip() if isinstance(name, str) else ""


def _normalize(name: str) -> str:
    """
    Normalize a name for comparison:
      - lowercase
      - remove underscores and dots
      - collapse multiple spaces into one
      - strip leading/trailing whitespace
    """
    result = name.lower()
    result = result.replace("_", " ").replace(".", " ")
    # Collapse multiple spaces
    result = " ".join(result.split())
    return result
