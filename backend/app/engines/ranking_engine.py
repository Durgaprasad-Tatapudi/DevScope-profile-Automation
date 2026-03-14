"""
DevScope — Ranking Engine
Assigns rank, percentile, and badge to bulk analysis results.
Used exclusively by the /analyze-bulk endpoint.
"""

from __future__ import annotations

from typing import Any


def assign_rankings(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Sort results by overall_score DESC, assign deterministic rank/percentile/badge.

    Mutates each dict in-place AND returns the list for convenience.
    Rows with errors are ranked last.

    Ranking is stable: ties retain their original row order.
    """
    total = len(results)
    if total == 0:
        return results

    # Stable sort: highest score first; errors sink to the bottom
    results.sort(
        key=lambda r: (
            r.get("error") is None,   # True (1) before False (0) → errors last
            r.get("overall_score", 0),  # descending via negative won't work with bools, 
        ),                              # so we reverse below
        reverse=True,
    )

    for idx, row in enumerate(results):
        rank = idx + 1
        percentile = round(100 - ((rank - 1) / total) * 100)

        if percentile >= 90:
            badge = "Elite Performer"
        elif percentile >= 75:
            badge = "Top Performer"
        elif percentile >= 50:
            badge = "Strong Candidate"
        elif percentile >= 30:
            badge = "Average Candidate"
        else:
            badge = "Needs Improvement"

        row["rank"] = rank
        row["percentile"] = percentile
        row["badge"] = badge

    return results
