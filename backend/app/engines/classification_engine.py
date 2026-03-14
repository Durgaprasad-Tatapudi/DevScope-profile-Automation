"""
DevScope — Classification Engine
Classifies developers into tiers and detects domain / language specialization.

Categories (mutually exclusive, priority-ordered):
──────────────────────────────────────────────────
  1. Contest-Oriented Developer  → contest_rating ≥ 1800
  2. Advanced Problem Solver     → overall_score ≥ 70  AND  hard_ratio ≥ 0.15
  3. Skill-Diverse Engineer      → unique_skills ≥ 12
  4. Intermediate Developer      → overall_score ≥ 35
  5. Beginner Coder              → everything else
"""

import logging

from app.utils.helpers import safe_get

logger = logging.getLogger("devscope.classification")

# ── Thresholds ────────────────────────────────────
_CONTEST_ORIENTED_RATING = 1800
_ADVANCED_SCORE = 70
_ADVANCED_HARD_RATIO = 0.15
_SKILL_DIVERSE_COUNT = 12
_INTERMEDIATE_SCORE = 35


class ClassificationEngine:
    """Classifies a developer into a tier, domain, and language specialization."""

    def classify(self, profile_data: dict, overall_score: float = None) -> dict:
        """
        Classify a developer profile.

        Args:
            profile_data: merged dict with 'leetcode', 'hackerrank', 'analyzed_platforms'.
            overall_score: pre-computed overall score from ScoringEngine (preferred).

        Returns:
            dict matching Classification model:
            {
                "category": str,
                "dominant_domain": str,
                "language_specialization": str
            }
        """
        lc = profile_data.get("leetcode") or {}
        hr = profile_data.get("hackerrank") or {}

        # ── Gather signals ────────────────────────
        contest_rating = float(safe_get(lc, "contest_rating", default=0) or 0)

        # Use pre-computed score if available, else fall back to raw signals
        if overall_score is None:
            overall_score = self._estimate_overall_score(lc, hr)

        hard_ratio = self._compute_hard_ratio(lc)
        unique_skills = self._count_unique_skills(lc, hr)

        # ── Category (priority order) ─────────────
        category = self._determine_category(
            contest_rating, overall_score, hard_ratio, unique_skills
        )

        # ── Dominant domain ───────────────────────
        dominant_domain = self._detect_dominant_domain(lc, hr)

        # ── Language specialization ───────────────
        language_specialization = self._detect_language(lc, hr)

        logger.info(
            "Classification — category=%s, domain=%s, language=%s",
            category, dominant_domain, language_specialization,
        )

        return {
            "category": category,
            "dominant_domain": dominant_domain,
            "language_specialization": language_specialization,
        }

    # ── Category Logic ────────────────────────────

    @staticmethod
    def _determine_category(
        contest_rating: float,
        overall_score: float,
        hard_ratio: float,
        unique_skills: int,
    ) -> str:
        """
        Assign a single category using priority-based rules.
        Higher-priority categories are checked first so they take precedence.
        """
        # Priority 1: Contest-Oriented Developer
        if contest_rating >= _CONTEST_ORIENTED_RATING:
            return "Contest-Oriented Developer"

        # Priority 2: Advanced Problem Solver
        if overall_score >= _ADVANCED_SCORE and hard_ratio >= _ADVANCED_HARD_RATIO:
            return "Advanced Problem Solver"

        # Priority 3: Skill-Diverse Engineer
        if unique_skills >= _SKILL_DIVERSE_COUNT:
            return "Skill-Diverse Engineer"

        # Priority 4: Intermediate Developer
        if overall_score >= _INTERMEDIATE_SCORE:
            return "Intermediate Developer"

        # Default
        return "Beginner Coder"

    # ── Domain Detection ──────────────────────────

    @staticmethod
    def _detect_dominant_domain(lc: dict, hr: dict) -> str:
        """
        Infer the dominant domain from skill tags.
        Groups tags into broad domains and picks the one with the most solved.
        """
        # Domain keyword mapping
        domain_keywords: dict[str, list[str]] = {
            "Algorithms": [
                "dynamic programming", "greedy", "backtracking",
                "divide and conquer", "recursion", "sorting", "searching",
                "binary search", "two pointers", "sliding window",
            ],
            "Data Structures": [
                "array", "string", "linked list", "stack", "queue",
                "hash table", "tree", "graph", "heap", "trie",
                "binary tree", "binary search tree", "matrix",
            ],
            "Mathematics": [
                "math", "number theory", "geometry", "combinatorics",
                "probability", "statistics", "bit manipulation",
            ],
            "Database": [
                "sql", "database", "mysql", "postgresql",
            ],
            "System Design": [
                "design", "system design", "oop", "object oriented",
            ],
        }

        # Build domain scores from LeetCode tags
        domain_scores: dict[str, int] = {d: 0 for d in domain_keywords}

        lc_tags = safe_get(lc, "skill_tags", default=[])
        for tag_entry in lc_tags:
            tag_name = ""
            tag_solved = 0
            if isinstance(tag_entry, dict):
                tag_name = tag_entry.get("tag", "").lower()
                tag_solved = int(tag_entry.get("problems_solved", 1))
            elif isinstance(tag_entry, str):
                tag_name = tag_entry.lower()
                tag_solved = 1

            for domain, keywords in domain_keywords.items():
                if any(kw in tag_name for kw in keywords):
                    domain_scores[domain] += tag_solved
                    break

        # Also consider HackerRank skills
        hr_skills = safe_get(hr, "skills", default=[])
        for skill_entry in hr_skills:
            skill_name = ""
            if isinstance(skill_entry, dict):
                skill_name = skill_entry.get("skill", "").lower()
            elif isinstance(skill_entry, str):
                skill_name = skill_entry.lower()

            for domain, keywords in domain_keywords.items():
                if any(kw in skill_name for kw in keywords):
                    domain_scores[domain] += 1
                    break

        # Pick highest-scored domain
        best_domain = max(domain_scores, key=domain_scores.get)  # type: ignore
        if domain_scores[best_domain] == 0:
            return "General Problem Solving"

        return best_domain

    # ── Language Detection ────────────────────────

    @staticmethod
    def _detect_language(lc: dict, hr: dict) -> str:
        """
        Determine the most-used programming language.
        Prefers LeetCode language stats (has problem counts), falls back to HackerRank badges.
        """
        # LeetCode languages — list of dicts: {language, problems_solved}
        lc_languages = safe_get(lc, "languages", default=[])
        if lc_languages:
            # Already sorted desc by problems_solved in the service
            top = lc_languages[0] if isinstance(lc_languages[0], dict) else {}
            lang = top.get("language", "")
            if lang:
                return lang

        # Fallback: HackerRank language badges
        hr_lang_badges = safe_get(hr, "language_badges", default=[])
        if hr_lang_badges:
            # Pick the badge with the most stars
            best = max(hr_lang_badges, key=lambda b: b.get("stars", 0) if isinstance(b, dict) else 0)
            lang = best.get("language", "") if isinstance(best, dict) else ""
            if lang:
                return lang

        return "Not Detected"

    # ── Score Helpers ─────────────────────────────

    @staticmethod
    def _estimate_overall_score(lc: dict, hr: dict) -> float:
        """
        Fallback overall score estimate when ScoringEngine result is not available.
        Uses the same formula as ScoringEngine.
        """
        easy = int(safe_get(lc, "easy_solved", default=0))
        medium = int(safe_get(lc, "medium_solved", default=0))
        hard = int(safe_get(lc, "hard_solved", default=0))

        raw_problem = (easy * 1) + (medium * 2) + (hard * 3)
        problem_score = min((raw_problem / 2570.0) * 100, 100.0)

        contest_rating = float(safe_get(lc, "contest_rating", default=0) or 0)
        competitive_score = min((contest_rating / 50.0 / 60.0) * 100, 100.0)

        active_days = int(safe_get(lc, "active_days", default=0))
        activity_score = min((active_days / 5.0 / 300.0) * 100, 100.0)

        lc_badges = len(safe_get(lc, "badges", default=[]))
        hr_badges = int(safe_get(hr, "total_badges", default=0))
        badge_score = min(((lc_badges + hr_badges) * 2 / 50.0) * 100, 100.0)

        return (problem_score + competitive_score + activity_score + badge_score) / 4.0

    @staticmethod
    def _compute_hard_ratio(lc: dict) -> float:
        """Compute the ratio of hard problems to total solved."""
        easy = int(safe_get(lc, "easy_solved", default=0))
        medium = int(safe_get(lc, "medium_solved", default=0))
        hard = int(safe_get(lc, "hard_solved", default=0))
        total = easy + medium + hard
        if total == 0:
            return 0.0
        return hard / total

    @staticmethod
    def _count_unique_skills(lc: dict, hr: dict) -> int:
        """Count union of skill/tag names across platforms."""
        names: set[str] = set()
        for item in safe_get(lc, "skill_tags", default=[]):
            tag = item.get("tag", "") if isinstance(item, dict) else str(item)
            if tag:
                names.add(tag.lower())
        for item in safe_get(hr, "skills", default=[]):
            skill = item.get("skill", "") if isinstance(item, dict) else str(item)
            if skill:
                names.add(skill.lower())
        return len(names)
