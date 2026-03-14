"""
DevScope — Summary Engine
Generates professional, recruiter-style executive summaries.

Approach:
  Pure rule-based — no AI/LLM API calls.
  Constructs 3–5 sentences from profile signals using templated fragments
  that are stitched together based on score tiers, classification,
  risk indicators, domain, and activity level.
"""

import logging

from app.utils.helpers import safe_get

logger = logging.getLogger("devscope.summary")


# ── Score-tier descriptors ────────────────────────
_SCORE_TIERS = [
    (80, "exceptional", "demonstrates outstanding proficiency"),
    (60, "strong", "shows solid technical capabilities"),
    (40, "moderate", "displays developing technical potential"),
    (20, "emerging", "is building foundational skills"),
    (0,  "early-stage", "is at the beginning of their coding journey"),
]

# ── Activity-level descriptors ────────────────────
_ACTIVITY_TIERS = [
    (300, "highly active", "with a remarkably consistent practice cadence"),
    (100, "regularly active", "with a steady and reliable practice habit"),
    (30,  "moderately active", "with room to increase consistency"),
    (0,   "minimally active", "and would benefit from more regular engagement"),
]


class SummaryEngine:
    """Produces a professional executive summary from profile data."""

    def generate_summary(
        self,
        profile_data: dict,
        overall_score: float = None,
        category: str = None,
        dominant_domain: str = None,
        language: str = None,
    ) -> dict:
        """
        Generate a natural-language summary.

        Args:
            profile_data: merged dict with 'leetcode', 'hackerrank',
                          'analyzed_platforms', 'candidate_name'.
            overall_score: pre-computed score from ScoringEngine (preferred).
            category: pre-computed category from ClassificationEngine.
            dominant_domain: pre-computed domain from ClassificationEngine.
            language: pre-computed language from ClassificationEngine.

        Returns:
            dict matching ExecutiveSummary model: {"summary_text": "..."}
        """
        lc = profile_data.get("leetcode") or {}
        hr = profile_data.get("hackerrank") or {}
        candidate = profile_data.get("candidate_name", "The candidate")
        platforms = profile_data.get("analyzed_platforms", [])

        # ── Gather signals ────────────────────────
        if overall_score is None:
            overall_score = self._estimate_score(lc, hr)

        active_days = int(safe_get(lc, "active_days", default=0))
        total_solved = int(safe_get(lc, "total_solved", default=0))
        hard_solved = int(safe_get(lc, "hard_solved", default=0))
        contest_rating = float(safe_get(lc, "contest_rating", default=0) or 0)
        badges_count = len(safe_get(lc, "badges", default=[])) + int(safe_get(hr, "total_badges", default=0))

        # Use passed classification or resolve inline
        if category is None:
            category = self._resolve_category(overall_score, hard_solved, total_solved, contest_rating, lc, hr)
        if dominant_domain is None:
            dominant_domain = self._resolve_domain(lc)
        if language is None:
            language = self._resolve_language(lc, hr)

        # ── Build sentences ───────────────────────
        sentences: list[str] = []

        # Sentence 1 — Opening with score tier
        score_label, score_phrase = self._score_descriptor(overall_score)
        sentences.append(
            f"{candidate} is an {score_label} developer who {score_phrase} "
            f"across the analyzed platform{'s' if len(platforms) > 1 else ''}."
        )

        # Sentence 2 — Problem-solving depth
        if total_solved > 0:
            hard_note = ""
            if hard_solved >= 50:
                hard_note = f", including an impressive {hard_solved} hard-level challenges"
            elif hard_solved >= 10:
                hard_note = f", with {hard_solved} hard-level problems demonstrating depth"
            sentences.append(
                f"They have solved {total_solved} problems{hard_note}, "
                f"primarily focused in {dominant_domain}."
            )

        # Sentence 3 — Competitive & specialization
        comp_fragment = self._competitive_fragment(contest_rating)
        lang_fragment = f"Their primary language specialization is {language}." if language != "Not Detected" else ""
        if comp_fragment or lang_fragment:
            sentences.append(" ".join(filter(None, [comp_fragment, lang_fragment])))

        # Sentence 4 — Activity level
        activity_label, activity_phrase = self._activity_descriptor(active_days)
        sentences.append(
            f"The candidate is {activity_label} on the platform, "
            f"{activity_phrase}."
        )

        # Sentence 5 — Closing evaluation
        closing = self._closing_statement(category, overall_score, badges_count)
        if closing:
            sentences.append(closing)

        summary_text = " ".join(sentences)

        logger.info("Summary generated — %d sentences, score_tier=%s", len(sentences), score_label)

        return {"summary_text": summary_text}

    # ── Descriptor Lookups ────────────────────────

    @staticmethod
    def _score_descriptor(score: float) -> tuple[str, str]:
        """Return (label, phrase) for the score tier."""
        for threshold, label, phrase in _SCORE_TIERS:
            if score >= threshold:
                return label, phrase
        return _SCORE_TIERS[-1][1], _SCORE_TIERS[-1][2]

    @staticmethod
    def _activity_descriptor(active_days: int) -> tuple[str, str]:
        """Return (label, phrase) for the activity tier."""
        for threshold, label, phrase in _ACTIVITY_TIERS:
            if active_days >= threshold:
                return label, phrase
        return _ACTIVITY_TIERS[-1][1], _ACTIVITY_TIERS[-1][2]

    @staticmethod
    def _competitive_fragment(contest_rating: float) -> str:
        """Build a sentence fragment about competitive performance."""
        if contest_rating >= 2000:
            return (
                f"With a contest rating of {int(contest_rating)}, "
                "they rank among top-tier competitive programmers."
            )
        if contest_rating >= 1500:
            return (
                f"Their contest rating of {int(contest_rating)} reflects "
                "meaningful competitive programming experience."
            )
        if contest_rating >= 1200:
            return (
                f"A contest rating of {int(contest_rating)} indicates "
                "growing competitive exposure."
            )
        if contest_rating > 0:
            return "They have some initial competitive programming experience."
        return ""

    @staticmethod
    def _closing_statement(category: str, score: float, badges: int) -> str:
        """Build a concluding sentence based on category and credentials."""
        if score >= 70:
            badge_note = f" backed by {badges} badge{'s' if badges != 1 else ''}" if badges > 0 else ""
            return (
                f"Overall, this profile reflects a {category.lower()}{badge_note}, "
                "well-suited for technically demanding roles."
            )
        if score >= 40:
            return (
                f"As a {category.lower()}, this candidate shows promising growth "
                "and is positioned for mid-level technical opportunities."
            )
        if score >= 20:
            return (
                f"Classified as a {category.lower()}, this candidate would benefit from "
                "continued practice and structured skill development."
            )
        return (
            f"As a {category.lower()}, this candidate is in the early stages "
            "and is recommended for entry-level or training-focused positions."
        )

    # ── Inline Signal Resolvers (fallbacks) ───────
    # Used only when pre-computed values are not passed in.

    @staticmethod
    def _estimate_score(lc: dict, hr: dict) -> float:
        """Fallback overall score estimate."""
        easy = int(safe_get(lc, "easy_solved", default=0))
        medium = int(safe_get(lc, "medium_solved", default=0))
        hard = int(safe_get(lc, "hard_solved", default=0))
        problem = min(((easy + medium * 2 + hard * 3) / 2570.0) * 100, 100.0)
        contest = min((float(safe_get(lc, "contest_rating", default=0) or 0) / 50.0 / 60.0) * 100, 100.0)
        activity = min((int(safe_get(lc, "active_days", default=0)) / 5.0 / 300.0) * 100, 100.0)
        badges_ct = len(safe_get(lc, "badges", default=[])) + int(safe_get(hr, "total_badges", default=0))
        badge = min((badges_ct * 2 / 50.0) * 100, 100.0)
        return (problem + contest + activity + badge) / 4.0

    @staticmethod
    def _resolve_category(score, hard, total, contest_rating, lc, hr):
        """Fallback category resolver."""
        hard_ratio = hard / total if total > 0 else 0.0
        skills = set()
        for t in safe_get(lc, "skill_tags", default=[]):
            tag = t.get("tag", "") if isinstance(t, dict) else str(t)
            if tag:
                skills.add(tag.lower())
        for s in safe_get(hr, "skills", default=[]):
            sk = s.get("skill", "") if isinstance(s, dict) else str(s)
            if sk:
                skills.add(sk.lower())

        if contest_rating >= 1800:
            return "Contest-Oriented Developer"
        if score >= 70 and hard_ratio >= 0.15:
            return "Advanced Problem Solver"
        if len(skills) >= 12:
            return "Skill-Diverse Engineer"
        if score >= 35:
            return "Intermediate Developer"
        return "Beginner Coder"

    @staticmethod
    def _resolve_domain(lc: dict) -> str:
        """Fallback domain resolver."""
        tags = safe_get(lc, "skill_tags", default=[])
        if not tags:
            return "General Problem Solving"
        top = tags[0] if isinstance(tags, list) and tags else {}
        return top.get("tag", "General Problem Solving") if isinstance(top, dict) else "General Problem Solving"

    @staticmethod
    def _resolve_language(lc: dict, hr: dict) -> str:
        """Fallback language resolver."""
        langs = safe_get(lc, "languages", default=[])
        if langs and isinstance(langs[0], dict):
            return langs[0].get("language", "Not Detected")
        hr_langs = safe_get(hr, "language_badges", default=[])
        if hr_langs and isinstance(hr_langs[0], dict):
            return hr_langs[0].get("language", "Not Detected")
        return "Not Detected"
