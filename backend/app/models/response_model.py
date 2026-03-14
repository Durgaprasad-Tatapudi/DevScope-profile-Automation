"""
DevScope — Response Models
Strongly-typed Pydantic models for the analysis API response.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


# ── Profile Overview ──────────────────────────────

class ProfileOverview(BaseModel):
    """Top-level metadata about the analyzed profile."""

    candidate_display_name: str = Field(
        ..., description="Name shown on the report"
    )
    analyzed_platforms: List[str] = Field(
        ..., description="List of platforms that were analyzed"
    )
    analysis_timestamp: str = Field(
        ..., description="ISO-8601 timestamp of when the analysis ran"
    )


# ── Platform Metrics ──────────────────────────────

class LeetCodeMetrics(BaseModel):
    """Metrics extracted from a LeetCode profile."""

    total_solved: int = Field(0, ge=0)
    easy_solved: int = Field(0, ge=0)
    medium_solved: int = Field(0, ge=0)
    hard_solved: int = Field(0, ge=0)
    acceptance_rate: float = Field(0.0, ge=0.0, le=100.0)
    ranking: Optional[int] = None
    contribution_points: int = Field(0, ge=0)
    reputation: int = Field(0, ge=0)
    active_days: int = Field(0, ge=0, description="Total active days on LeetCode")
    max_streak: int = Field(0, ge=0, description="Longest daily streak")


class HackerRankMetrics(BaseModel):
    """Metrics extracted from a HackerRank profile."""

    badges_count: int = Field(0, ge=0)
    certificates_count: int = Field(0, ge=0)
    total_challenges_solved: int = Field(0, ge=0)
    followers_count: int = Field(0, ge=0)
    skills: List[str] = Field(default_factory=list)


# ── Difficulty Analysis ───────────────────────────

class DifficultyAnalysis(BaseModel):
    """Breakdown of problem-solving across difficulty levels."""

    easy_ratio: float = Field(0.0, ge=0.0, le=1.0)
    medium_ratio: float = Field(0.0, ge=0.0, le=1.0)
    hard_ratio: float = Field(0.0, ge=0.0, le=1.0)
    balance_score: float = Field(
        0.0, ge=0.0, le=100.0,
        description="How balanced the difficulty distribution is (0-100)"
    )


# ── Score Breakdown ───────────────────────────────

class ScoreBreakdown(BaseModel):
    """Granular scoring across multiple competency axes."""

    overall_score: float = Field(0.0, ge=0.0, le=100.0)
    problem_score: float = Field(0.0, ge=0.0, le=100.0)
    competitive_score: float = Field(0.0, ge=0.0, le=100.0)
    skill_score: float = Field(0.0, ge=0.0, le=100.0)
    activity_score: float = Field(0.0, ge=0.0, le=100.0)
    badge_score: float = Field(0.0, ge=0.0, le=100.0)


# ── Risk Indicators ──────────────────────────────

class RiskIndicators(BaseModel):
    """Flags and severity for potential risk signals in the profile."""

    risk_flags: List[str] = Field(
        default_factory=list,
        description="Human-readable risk observations"
    )
    severity_level: str = Field(
        "low",
        description="Overall severity: low | medium | high | critical"
    )


# ── Classification ────────────────────────────────

class Classification(BaseModel):
    """Developer tier and domain classification."""

    category: str = Field(
        ..., description="e.g. Beginner, Intermediate, Advanced, Expert"
    )
    dominant_domain: str = Field(
        ..., description="Primary domain — e.g. Algorithms, Data Structures"
    )
    language_specialization: str = Field(
        ..., description="Most-used language inferred from profile"
    )


# ── Executive Summary ─────────────────────────────

class ExecutiveSummary(BaseModel):
    """Natural-language summary of the analysis."""

    summary_text: str = Field(
        ..., description="Human-readable paragraph summarizing findings"
    )


# ── Hiring Recommendation ─────────────────────────

class HiringRecommendation(BaseModel):
    """AI-generated hiring recommendation."""

    summary: str = Field("", description="Natural-language recommendation summary")
    hire_recommendation: str = Field(
        "Consider", description="Strong Hire | Consider | Risky"
    )
    reasoning_points: List[str] = Field(
        default_factory=list, description="Detailed reasoning bullets"
    )


# ── Score Composition ─────────────────────────────

class ScoreComposition(BaseModel):
    """Relative weight breakdown for visualizing score composition via pie chart."""

    problem_solving_weight: float = Field(0.0, ge=0.0, le=100.0)
    contest_weight: float = Field(0.0, ge=0.0, le=100.0)
    consistency_weight: float = Field(0.0, ge=0.0, le=100.0)
    risk_penalty: float = Field(0.0, ge=0.0, le=100.0)


# ── Identity Overview ─────────────────────────────

class IdentityOverview(BaseModel):
    """Cross-platform identity matching verdict."""

    identity_status: str = Field(
        ..., description="same | different | single"
    )
    confidence_score: int = Field(
        ..., ge=0, le=100, description="Identity match confidence 0-100"
    )
    display_name: str = Field(
        ..., description="Final resolved display name (or 'Comparison: X vs Y')"
    )
    name_confidence: str = Field(
        "Medium", description="Confidence level label (Low/Medium/High)"
    )
    primary_name: str = Field(
        ..., description="Resolved primary display name"
    )
    secondary_name: Optional[str] = Field(
        None, description="Second platform name (only when different)"
    )
    identity_explanation: List[str] = Field(
        default_factory=list, description="Human-readable identity signal explanations"
    )


# ── Top-Level Response ────────────────────────────

class AnalysisData(BaseModel):
    """Full analysis payload nested inside the API response."""

    mode: str = Field(
        "merged",
        description="Response mode: merged | single | comparison",
    )
    identity: IdentityOverview
    profile_overview: ProfileOverview
    overall_score: float = Field(0.0, ge=0.0, le=100.0)
    leetcode_metrics: Optional[LeetCodeMetrics] = None
    hackerrank_metrics: Optional[HackerRankMetrics] = None
    difficulty_analysis: DifficultyAnalysis
    score_breakdown: ScoreBreakdown
    risk_analysis: RiskIndicators
    classification: Classification
    executive_summary: ExecutiveSummary
    recommendation: Optional[HiringRecommendation] = None
    score_composition: Optional[ScoreComposition] = None

    # ── Comparison-mode fields (populated only when mode="comparison") ──
    lc_score_breakdown: Optional[ScoreBreakdown] = None
    hr_score_breakdown: Optional[ScoreBreakdown] = None
    lc_classification: Optional[Classification] = None
    hr_classification: Optional[Classification] = None
    lc_risk_analysis: Optional[RiskIndicators] = None
    hr_risk_analysis: Optional[RiskIndicators] = None
    lc_executive_summary: Optional[ExecutiveSummary] = None
    hr_executive_summary: Optional[ExecutiveSummary] = None


class BulkSummary(BaseModel):
    """Per-row result inside a bulk analysis response."""

    row: int = Field(..., ge=1, description="1-based row number from the CSV")
    display_label: str = Field(..., description="Identity-aware display name")
    mode: str = Field(..., description="merged | single | comparison")
    identity_status: str = Field(..., description="same | different | single")
    confidence_score: int = Field(0, ge=0, le=100)
    overall_score: float = Field(0.0, ge=0.0, le=100.0)
    risk_level: str = Field("low", description="low | medium | high | critical")
    rank: int = Field(0, ge=0, description="1-based rank by score (0 = unranked)")
    percentile: int = Field(0, ge=0, le=100, description="Percentile within the batch")
    badge: str = Field("Needs Improvement", description="Performance badge label")
    recommendation: str = Field("Consider", description="Hiring recommendation verdict")
    error: Optional[str] = Field(None, description="Non-null if row processing failed")
    analysis_data: Optional[AnalysisData] = Field(
        None, description="Full analysis payload for drill-down (null on error)"
    )


class BulkResponse(BaseModel):
    """Envelope returned by the /analyze-bulk endpoint."""

    success: bool
    total_rows: int = Field(..., ge=0)
    processed: int = Field(..., ge=0)
    failed: int = Field(..., ge=0)
    results: List[BulkSummary] = Field(default_factory=list)


class ProfileResponse(BaseModel):
    """Envelope returned by the /analyze endpoint."""

    success: bool
    message: str
    data: Optional[AnalysisData] = None
