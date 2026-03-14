"""
DevScope — Recommendation Engine
AI-powered hiring recommendation based on scoring, risk, and identity signals.
Stateless, no database.
"""

from __future__ import annotations


def generate_recommendation(
    overall_score: float,
    risk_level: str,
    hard_solved: int,
    identity_confidence: int,
) -> dict:
    """
    Generate a hiring recommendation verdict with reasoning.

    Returns:
        dict with keys:
            summary              – natural-language paragraph
            hire_recommendation  – "Strong Hire" | "Consider" | "Risky"
            reasoning_points     – List[str]
    """
    risk_low = risk_level.lower() in ("low",)
    risk_medium = risk_level.lower() in ("medium",)
    reasoning: list[str] = []

    # ── Verdict Logic ─────────────────────────────
    if overall_score >= 85 and risk_low:
        verdict = "Strong Hire"
    elif overall_score >= 70:
        verdict = "Consider"
    else:
        verdict = "Risky"

    # ── Reasoning Points ──────────────────────────
    # Score signals
    if overall_score >= 85:
        reasoning.append(f"Excellent overall score of {overall_score:.1f}/100 demonstrates strong technical ability.")
    elif overall_score >= 70:
        reasoning.append(f"Good overall score of {overall_score:.1f}/100 shows solid fundamentals.")
    elif overall_score >= 50:
        reasoning.append(f"Moderate score of {overall_score:.1f}/100 — may need further evaluation.")
    else:
        reasoning.append(f"Low overall score of {overall_score:.1f}/100 raises concerns about technical readiness.")

    # Hard problems
    if hard_solved >= 50:
        reasoning.append(f"Solved {hard_solved} hard problems — exceptional algorithmic depth.")
    elif hard_solved >= 20:
        reasoning.append(f"Solved {hard_solved} hard problems — good problem-solving range.")
    elif hard_solved >= 5:
        reasoning.append(f"Solved {hard_solved} hard problems — limited exposure to challenging problems.")
    else:
        reasoning.append(f"Only {hard_solved} hard problems solved — minimal advanced challenge experience.")

    # Risk
    if risk_low:
        reasoning.append("Low risk profile — no significant red flags detected.")
    elif risk_medium:
        reasoning.append("Medium risk level — some concerns noted that warrant discussion.")
    else:
        reasoning.append(f"High risk ({risk_level}) — significant red flags require careful review.")

    # Identity confidence
    if identity_confidence >= 80:
        reasoning.append(f"Identity confidence at {identity_confidence}% — cross-platform profiles reliably linked.")
    elif identity_confidence >= 50:
        reasoning.append(f"Identity confidence at {identity_confidence}% — moderate certainty in profile ownership.")
    elif identity_confidence > 0:
        reasoning.append(f"Low identity confidence ({identity_confidence}%) — profile verification recommended.")

    # ── Summary Paragraph ─────────────────────────
    if verdict == "Strong Hire":
        summary = (
            f"This candidate demonstrates exceptional technical capability with an overall score of "
            f"{overall_score:.1f}/100 and a clean risk profile. With {hard_solved} hard problems solved, "
            f"they show strong algorithmic depth. Recommended for advancement to the next interview stage."
        )
    elif verdict == "Consider":
        summary = (
            f"This candidate shows promising technical skills with a score of {overall_score:.1f}/100. "
            f"While not without areas for improvement, their profile indicates solid fundamentals. "
            f"Consider for a technical interview to assess fit and growth potential."
        )
    else:
        summary = (
            f"This candidate's profile raises some concerns with a score of {overall_score:.1f}/100. "
            f"Limited hard problem experience ({hard_solved} solved) and risk indicators suggest "
            f"additional screening may be warranted before proceeding."
        )

    return {
        "summary": summary,
        "hire_recommendation": verdict,
        "reasoning_points": reasoning,
    }
