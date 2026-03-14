"""
DevScope — Scoring Engine
Computes developer proficiency scores from normalized profile data.

Scoring Formula:
──────────────────────────────────────────────────────
  problem_score     = (easy * 1) + (medium * 2) + (hard * 3)
  competitive_score = contest_rating / 50
  skill_score       = number_of_skill_tags * 2
  activity_score    = active_days / 5
  badge_score       = total_badges * 2

  raw_total         = sum of all sub-scores
  overall_score     = (raw_total / MAX_RAW) * 100   → capped at 100
──────────────────────────────────────────────────────
"""

import logging

from app.utils.helpers import safe_get

logger = logging.getLogger("devscope.scoring")

# ── Theoretical maximum per sub-score ─────────────
# Used to normalize the total to 0-100.
# Reasoning:
#   problem  → 500 easy + 500 med*2 + 200 hard*3 = 500 + 1000 + 600 = 2100  → cap at 2100
#   competitive → 3000 rating / 50 = 60
#   skill    → 30 tags * 2 = 60
#   activity → 1500 days / 5 = 300
#   badge    → 25 badges * 2 = 50
# Total theoretical max ≈ 2570 (rounded up to give headroom)
_MAX_RAW_SCORE = 2570.0

# ── Sub-score caps (prevent any single axis from dominating) ──
_CAP_PROBLEM = 100.0
_CAP_COMPETITIVE = 100.0
_CAP_SKILL = 100.0
_CAP_ACTIVITY = 100.0
_CAP_BADGE = 100.0


def _clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    """Clamp a value between low and high."""
    return max(low, min(value, high))


class ScoringEngine:
    """Calculates overall and category-level developer scores."""

    def calculate_score(self, profile_data: dict) -> dict:
        """
        Compute all sub-scores and an overall score from aggregated profile data.

        Args:
            profile_data: merged dict with keys 'leetcode', 'hackerrank', 'analyzed_platforms'.

        Returns:
            dict with 'score_breakdown' and 'difficulty_analysis' keys,
            matching the response model contract.
        """
        lc = profile_data.get("leetcode") or {}
        hr = profile_data.get("hackerrank") or {}

        # ── Difficulty counts (LeetCode-sourced) ──
        easy = int(safe_get(lc, "easy_solved", default=0))
        medium = int(safe_get(lc, "medium_solved", default=0))
        hard = int(safe_get(lc, "hard_solved", default=0))
        total_solved = easy + medium + hard

        # ── Problem Score ─────────────────────────
        # Weights: easy × 1, medium × 2, hard × 3
        # Harder problems contribute more to the score.
        raw_problem = (easy * 1) + (medium * 2) + (hard * 3)
        problem_score = _clamp(
            (raw_problem / _MAX_RAW_SCORE) * 100,
            high=_CAP_PROBLEM,
        )

        # ── Competitive Score ─────────────────────
        # contest_rating / 50 — a rating of 2500 yields 50 raw points.
        contest_rating = float(safe_get(lc, "contest_rating", default=0) or 0)
        raw_competitive = contest_rating / 50.0
        competitive_score = _clamp(
            (raw_competitive / 60.0) * 100,  # 60 is our theoretical max (3000/50)
            high=_CAP_COMPETITIVE,
        )

        # ── Skill Score ───────────────────────────
        # Each unique skill tag awards 2 points.
        lc_tags = safe_get(lc, "skill_tags", default=[])
        hr_skills = safe_get(hr, "skills", default=[])
        # Combine unique tag names from both platforms
        unique_skills = self._count_unique_skills(lc_tags, hr_skills)
        raw_skill = unique_skills * 2
        skill_score = _clamp(
            (raw_skill / 60.0) * 100,  # 60 = 30 tags × 2
            high=_CAP_SKILL,
        )

        # ── Activity Score ────────────────────────
        # active_days / 5 — 1500 active days → 300 raw points.
        active_days = int(safe_get(lc, "active_days", default=0))
        raw_activity = active_days / 5.0
        activity_score = _clamp(
            (raw_activity / 300.0) * 100,  # 300 = 1500/5
            high=_CAP_ACTIVITY,
        )

        # ── Badge Score ───────────────────────────
        # Each badge awards 2 points. Combines LeetCode + HackerRank badges.
        lc_badges = len(safe_get(lc, "badges", default=[]))
        hr_badges = int(safe_get(hr, "total_badges", default=0))
        total_badges = lc_badges + hr_badges
        raw_badge = total_badges * 2
        badge_score = _clamp(
            (raw_badge / 50.0) * 100,  # 50 = 25 badges × 2
            high=_CAP_BADGE,
        )

        # ── Overall Score ─────────────────────────
        # Weighted average of all sub-scores (equal weight).
        overall_score = _clamp(
            (problem_score + competitive_score + skill_score + activity_score + badge_score) / 5.0
        )

        # ── Difficulty Analysis ───────────────────
        difficulty_analysis = self._compute_difficulty_analysis(easy, medium, hard, total_solved)

        logger.info(
            "Scores — overall=%.1f  problem=%.1f  competitive=%.1f  "
            "skill=%.1f  activity=%.1f  badge=%.1f",
            overall_score, problem_score, competitive_score,
            skill_score, activity_score, badge_score,
        )

        return {
            "score_breakdown": {
                "overall_score": round(overall_score, 2),
                "problem_score": round(problem_score, 2),
                "competitive_score": round(competitive_score, 2),
                "skill_score": round(skill_score, 2),
                "activity_score": round(activity_score, 2),
                "badge_score": round(badge_score, 2),
            },
            "difficulty_analysis": difficulty_analysis,
        }

    # ── Helpers ───────────────────────────────────

    @staticmethod
    def _count_unique_skills(lc_tags: list, hr_skills: list) -> int:
        """Count the union of skill/tag names across both platforms."""
        names: set[str] = set()

        # LeetCode tags: list of dicts with 'tag' key
        for item in lc_tags:
            if isinstance(item, dict):
                tag = item.get("tag", "")
            else:
                tag = str(item)
            if tag:
                names.add(tag.lower())

        # HackerRank skills: list of dicts with 'skill' key or plain strings
        for item in hr_skills:
            if isinstance(item, dict):
                skill = item.get("skill", "")
            else:
                skill = str(item)
            if skill:
                names.add(skill.lower())

        return len(names)

    @staticmethod
    def _compute_difficulty_analysis(
        easy: int, medium: int, hard: int, total: int
    ) -> dict:
        """
        Calculate difficulty ratios and a balance score.

        Balance Score (0-100):
            Ideal distribution ≈ 40% easy, 40% medium, 20% hard.
            Balance = 100 - (deviation from ideal * penalty).
            A perfectly balanced profile scores 100.
        """
        if total == 0:
            return {
                "easy_ratio": 0.0,
                "medium_ratio": 0.0,
                "hard_ratio": 0.0,
                "balance_score": 0.0,
            }

        easy_ratio = round(easy / total, 4)
        medium_ratio = round(medium / total, 4)
        hard_ratio = round(hard / total, 4)

        # Ideal targets
        ideal_easy = 0.40
        ideal_medium = 0.40
        ideal_hard = 0.20

        # Sum of absolute deviations from ideal (max possible = 2.0)
        deviation = (
            abs(easy_ratio - ideal_easy)
            + abs(medium_ratio - ideal_medium)
            + abs(hard_ratio - ideal_hard)
        )

        # Convert deviation to a 0-100 score (0 deviation = 100, max deviation = 0)
        balance_score = _clamp(100.0 * (1.0 - deviation / 1.6))

        return {
            "easy_ratio": easy_ratio,
            "medium_ratio": medium_ratio,
            "hard_ratio": hard_ratio,
            "balance_score": round(balance_score, 2),
        }
