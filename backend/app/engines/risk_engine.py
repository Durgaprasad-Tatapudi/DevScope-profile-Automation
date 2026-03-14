"""
DevScope — Risk Engine
Evaluates developer risk indicators based on profile patterns.

Risk Flags (each triggers if condition is met):
──────────────────────────────────────────────────
  1. hard_solved < 10           → "Limited Hard Exposure"
  2. active_days < 30           → "Low Recent Activity"
  3. certificates_count == 0    → "No Certifications"
  4. unique_skill_tags < 5      → "Low Skill Diversity"
  5. contest_rating < 1200      → "Low Competitive Exposure"

Severity Levels:
──────────────────────────────────────────────────
  0 flags       → "low"
  1-2 flags     → "medium"
  3+ flags      → "high"
"""

import logging

from app.utils.helpers import safe_get

logger = logging.getLogger("devscope.risk")

# ── Thresholds (centralised for easy tuning) ──────
_THRESHOLD_HARD_SOLVED = 10
_THRESHOLD_ACTIVE_DAYS = 30
_THRESHOLD_SKILL_TAGS = 5
_THRESHOLD_CONTEST_RATING = 1200


class RiskEngine:
    """Assesses risk level of a developer profile."""

    def evaluate_risk(self, profile_data: dict) -> dict:
        """
        Evaluate risk indicators from aggregated profile data.

        Args:
            profile_data: merged dict with 'leetcode' and 'hackerrank' keys.

        Returns:
            dict matching RiskIndicators model:
            {
                "risk_flags": [...],
                "severity_level": "low" | "medium" | "high"
            }
        """
        lc = profile_data.get("leetcode") or {}
        hr = profile_data.get("hackerrank") or {}

        flags: list[str] = []

        # ── 1. Limited Hard Exposure ──────────────
        # Developers who avoid hard problems may lack depth.
        hard_solved = int(safe_get(lc, "hard_solved", default=0))
        if hard_solved < _THRESHOLD_HARD_SOLVED:
            flags.append(
                f"Limited Hard Exposure — only {hard_solved} hard "
                f"problem(s) solved (threshold: {_THRESHOLD_HARD_SOLVED})"
            )

        # ── 2. Low Recent Activity ────────────────
        # Fewer than 30 active days signals infrequent practice.
        active_days = int(safe_get(lc, "active_days", default=0))
        if active_days < _THRESHOLD_ACTIVE_DAYS:
            flags.append(
                f"Low Recent Activity — {active_days} active day(s) "
                f"(threshold: {_THRESHOLD_ACTIVE_DAYS})"
            )

        # ── 3. No Certifications ──────────────────
        # Absence of HackerRank certifications may indicate
        # the candidate hasn't validated their skills formally.
        certs_count = int(safe_get(hr, "certificates_count", default=0))
        if certs_count == 0:
            flags.append("No Certifications — no HackerRank certificates found")

        # ── 4. Low Skill Diversity ────────────────
        # Fewer than 5 unique skill tags across platforms.
        unique_tags = self._count_unique_tags(lc, hr)
        if unique_tags < _THRESHOLD_SKILL_TAGS:
            flags.append(
                f"Low Skill Diversity — {unique_tags} unique skill tag(s) "
                f"(threshold: {_THRESHOLD_SKILL_TAGS})"
            )

        # ── 5. Low Competitive Exposure ───────────
        # A low or absent contest rating suggests limited contest participation.
        contest_rating = float(safe_get(lc, "contest_rating", default=0) or 0)
        if contest_rating < _THRESHOLD_CONTEST_RATING:
            rating_display = int(contest_rating) if contest_rating else "N/A"
            flags.append(
                f"Low Competitive Exposure — contest rating {rating_display} "
                f"(threshold: {_THRESHOLD_CONTEST_RATING})"
            )

        # ── Determine severity ────────────────────
        severity = self._compute_severity(len(flags))

        logger.info(
            "Risk evaluation — %d flag(s), severity=%s", len(flags), severity
        )

        return {
            "risk_flags": flags,
            "severity_level": severity,
        }

    # ── Helpers ───────────────────────────────────

    @staticmethod
    def _compute_severity(flag_count: int) -> str:
        """
        Map flag count to severity label.

        0 flags       → low     (minimal risk)
        1-2 flags     → medium  (some areas need attention)
        3+ flags      → high    (significant gaps)
        """
        if flag_count == 0:
            return "low"
        if flag_count <= 2:
            return "medium"
        return "high"

    @staticmethod
    def _count_unique_tags(lc: dict, hr: dict) -> int:
        """Count the union of skill/tag names from both platforms."""
        names: set[str] = set()

        # LeetCode skill_tags — list of dicts with 'tag' key
        for item in safe_get(lc, "skill_tags", default=[]):
            tag = item.get("tag", "") if isinstance(item, dict) else str(item)
            if tag:
                names.add(tag.lower())

        # HackerRank skills — list of dicts with 'skill' key or strings
        for item in safe_get(hr, "skills", default=[]):
            skill = item.get("skill", "") if isinstance(item, dict) else str(item)
            if skill:
                names.add(skill.lower())

        return len(names)
