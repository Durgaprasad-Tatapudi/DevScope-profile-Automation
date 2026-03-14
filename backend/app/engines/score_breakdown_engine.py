"""
DevScope — Score Breakdown Engine
Computes relative weight contributions for the overall score.
Used to render a pie/doughnut chart on the frontend.
Stateless, no database.
"""

from __future__ import annotations

from typing import Any, Optional


def generate_breakdown(
    leetcode_data: Optional[dict[str, Any]],
    hackerrank_data: Optional[dict[str, Any]],
) -> dict:
    """
    Compute the relative weight composition of the overall technical score.

    Returns:
        dict with keys:
            problem_solving_weight – float (0-100)
            contest_weight         – float (0-100)
            consistency_weight     – float (0-100)
            risk_penalty           – float (0-100, negative contribution)
    """
    lc = leetcode_data or {}
    hr = hackerrank_data or {}

    # ── Raw signals ───────────────────────────────
    total_solved = lc.get("total_solved", 0) or 0
    hard_solved = lc.get("hard_solved", 0) or 0
    medium_solved = lc.get("medium_solved", 0) or 0
    ranking = lc.get("ranking", 0) or 0
    badges = hr.get("badges_count", 0) or 0
    certs = hr.get("certificates_count", 0) or 0
    active_days = lc.get("active_days", 0) or 0
    max_streak = lc.get("max_streak", 0) or 0

    # ── Problem-solving weight ────────────────────
    # Based on volume + difficulty mix
    ps_raw = min(total_solved * 0.3 + hard_solved * 2 + medium_solved * 0.8, 100)

    # ── Contest / competitive weight ──────────────
    # Based on ranking quality + badges
    contest_raw = 0.0
    if ranking > 0:
        if ranking <= 10000:
            contest_raw += 40
        elif ranking <= 50000:
            contest_raw += 25
        elif ranking <= 200000:
            contest_raw += 10
    contest_raw += min(badges * 8 + certs * 12, 60)
    contest_raw = min(contest_raw, 100)

    # ── Consistency weight ────────────────────────
    # Based on active days + streak
    consistency_raw = min(active_days * 0.5 + max_streak * 1.5, 100)

    # ── Risk penalty ──────────────────────────────
    # Detected from low activity, no hard problems, etc.
    risk_penalty = 0.0
    if total_solved == 0 and badges == 0:
        risk_penalty = 30.0
    elif hard_solved == 0:
        risk_penalty += 10.0
    if active_days == 0 and max_streak == 0:
        risk_penalty += 10.0
    risk_penalty = min(risk_penalty, 100)

    # ── Normalize to percentages ──────────────────
    total = ps_raw + contest_raw + consistency_raw + risk_penalty
    if total == 0:
        return {
            "problem_solving_weight": 25.0,
            "contest_weight": 25.0,
            "consistency_weight": 25.0,
            "risk_penalty": 25.0,
        }

    return {
        "problem_solving_weight": round(ps_raw / total * 100, 1),
        "contest_weight": round(contest_raw / total * 100, 1),
        "consistency_weight": round(consistency_raw / total * 100, 1),
        "risk_penalty": round(risk_penalty / total * 100, 1),
    }
