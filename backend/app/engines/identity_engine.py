"""
DevScope — Identity Engine
Cross-platform identity detection: determines whether profiles from different
platforms belong to the same person.

Returns an identity verdict with confidence score so downstream logic can
decide whether to merge or separate the analysis.
"""

from typing import Optional


def analyze_identity(
    leetcode_data: Optional[dict],
    hackerrank_data: Optional[dict],
) -> dict:
    """
    Determine whether the provided platform profiles belong to the same person.

    Args:
        leetcode_data: Normalized LeetCode profile dict.
        hackerrank_data: Normalized HackerRank profile dict.

    Returns:
        dict with keys:
            identity_status       – "same" | "different" | "single"
            confidence_score      – 0–100
            primary_name          – resolved display name
            secondary_name        – second platform name (only if "different")
            identity_explanation  – List[str] of human-readable signal descriptions
    """

    has_lc = leetcode_data is not None
    has_hr = hackerrank_data is not None

    # ── Single platform ───────────────────────
    if has_lc and not has_hr:
        return {
            "identity_status": "single",
            "confidence_score": 100,
            "primary_name": _resolve_primary(leetcode_data, None),
            "secondary_name": None,
            "identity_explanation": ["Single platform analysis — LeetCode only"],
        }

    if has_hr and not has_lc:
        return {
            "identity_status": "single",
            "confidence_score": 100,
            "primary_name": _resolve_primary(None, hackerrank_data),
            "secondary_name": None,
            "identity_explanation": ["Single platform analysis — HackerRank only"],
        }

    if not has_lc and not has_hr:
        return {
            "identity_status": "single",
            "confidence_score": 0,
            "primary_name": "Unknown Candidate",
            "secondary_name": None,
            "identity_explanation": ["No platform data available"],
        }

    # ── Both platforms present — compute identity score ──
    lc_display = _safe_str(leetcode_data, "profile_display_name")
    hr_display = _safe_str(hackerrank_data, "profile_display_name")
    lc_username = _safe_str(leetcode_data, "username")
    hr_username = _safe_str(hackerrank_data, "username")
    lc_linkedin = _safe_str(leetcode_data, "linkedin_url")
    hr_linkedin = _safe_str(hackerrank_data, "linkedin_url")
    lc_github = _safe_str(leetcode_data, "github_url")
    hr_github = _safe_str(hackerrank_data, "github_url")

    score = 0
    explanations: list[str] = []

    # Display name match (+40)
    if lc_display and hr_display:
        if _normalize(lc_display) == _normalize(hr_display):
            score += 40
            explanations.append("Display names match across platforms")
        else:
            explanations.append("Display names differ between platforms")
    else:
        explanations.append("Display name missing on one or both platforms")

    # Username similarity (+30)
    if lc_username and hr_username:
        sim = _similarity(lc_username.lower(), hr_username.lower())
        if sim >= 0.80:
            score += 30
            explanations.append(f"Usernames highly similar ({sim:.0%} match)")
        else:
            explanations.append(f"Usernames have low similarity ({sim:.0%} match)")
    else:
        explanations.append("Username missing on one or both platforms")

    # Name containment (+20)
    if lc_display and hr_display:
        norm_lc = _normalize(lc_display)
        norm_hr = _normalize(hr_display)
        if norm_lc and norm_hr and (norm_lc in norm_hr or norm_hr in norm_lc):
            score += 20
            explanations.append("One display name contains the other")

    # LinkedIn URL match (+50)
    if lc_linkedin and hr_linkedin:
        if lc_linkedin.rstrip("/").lower() == hr_linkedin.rstrip("/").lower():
            score += 50
            explanations.append("LinkedIn profiles match")
        else:
            explanations.append("LinkedIn profiles differ")

    # GitHub URL match (+50)
    if lc_github and hr_github:
        if lc_github.rstrip("/").lower() == hr_github.rstrip("/").lower():
            score += 50
            explanations.append("GitHub profiles match")
        else:
            explanations.append("GitHub profiles differ")

    # Clamp
    score = min(score, 100)

    # ── Decision ──────────────────────────────
    if score >= 60:
        identity_status = "same"
        primary = _resolve_primary(leetcode_data, hackerrank_data)
        secondary = None
        explanations.append(f"Conclusion: profiles likely belong to the same person (score {score}/100)")
    else:
        identity_status = "different"
        primary = lc_display or lc_username or "Unknown"
        secondary = hr_display or hr_username or "Unknown"
        explanations.append(f"Conclusion: profiles likely belong to different people (score {score}/100)")

    return {
        "identity_status": identity_status,
        "confidence_score": score,
        "primary_name": primary,
        "secondary_name": secondary,
        "identity_explanation": explanations,
    }


# ── Private Helpers ──────────────────────────────


def _safe_str(data: Optional[dict], key: str) -> str:
    """Safely extract a string value from a dict."""
    if not data or not isinstance(data, dict):
        return ""
    val = data.get(key, "")
    return val.strip() if isinstance(val, str) else ""


def _normalize(name: str) -> str:
    """Normalize a name for comparison: lowercase, remove separators, collapse spaces."""
    result = name.lower()
    result = result.replace("_", " ").replace(".", " ").replace("-", " ")
    return " ".join(result.split())


def _similarity(a: str, b: str) -> float:
    """
    Simple character-level similarity ratio (0.0–1.0).
    Uses longest common subsequence length over max length.
    No external library required.
    """
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0

    # LCS length via DP
    m, n = len(a), len(b)
    prev = [0] * (n + 1)
    for i in range(1, m + 1):
        curr = [0] * (n + 1)
        for j in range(1, n + 1):
            if a[i - 1] == b[j - 1]:
                curr[j] = prev[j - 1] + 1
            else:
                curr[j] = max(prev[j], curr[j - 1])
        prev = curr

    lcs_len = prev[n]
    return (2.0 * lcs_len) / (m + n)


def _resolve_primary(
    leetcode_data: Optional[dict],
    hackerrank_data: Optional[dict],
) -> str:
    """Pick the best primary display name from platform data."""
    lc_name = _safe_str(leetcode_data, "profile_display_name") if leetcode_data else ""
    hr_name = _safe_str(hackerrank_data, "profile_display_name") if hackerrank_data else ""

    if lc_name:
        return lc_name
    if hr_name:
        return hr_name
    return "Unknown Candidate"
