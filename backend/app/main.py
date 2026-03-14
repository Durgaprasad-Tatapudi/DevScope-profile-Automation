"""
DevScope — FastAPI Application Entry Point
Routing and integration layer only. No business logic lives here.
"""

import asyncio
import csv
import io
import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request, UploadFile, File, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.models.request_model import ProfileRequest
from app.models.response_model import (
    ProfileResponse,
    AnalysisData,
    ProfileOverview,
    IdentityOverview,
    LeetCodeMetrics,
    HackerRankMetrics,
    DifficultyAnalysis,
    ScoreBreakdown,
    RiskIndicators,
    Classification,
    ExecutiveSummary,
    HiringRecommendation,
    ScoreComposition,
    BulkSummary,
    BulkResponse,
)

# ── Services ──────────────────────────────────────
from app.services.leetcode_service import LeetCodeService
from app.services.hackerrank_service import HackerRankService

# ── Engines ───────────────────────────────────────
from app.engines.scoring_engine import ScoringEngine
from app.engines.risk_engine import RiskEngine
from app.engines.classification_engine import ClassificationEngine
from app.engines.summary_engine import SummaryEngine
from app.engines.name_resolution_engine import resolve_candidate_name
from app.engines.identity_engine import analyze_identity
from app.engines.recommendation_engine import generate_recommendation
from app.engines.score_breakdown_engine import generate_breakdown

# ── Logging Setup ─────────────────────────────────
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("devscope")

# ── Rate Limiter ──────────────────────────────────
limiter = Limiter(key_func=get_remote_address)

# ── Service & Engine Instances ────────────────────
leetcode_service = LeetCodeService()
hackerrank_service = HackerRankService()

scoring_engine = ScoringEngine()
risk_engine = RiskEngine()
classification_engine = ClassificationEngine()
summary_engine = SummaryEngine()


# ── Lifespan ──────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    logger.info("DevScope API starting up — v%s", settings.APP_VERSION)
    yield
    logger.info("DevScope API shutting down.")


# ── FastAPI App ───────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Developer profile analysis and scoring engine",
    lifespan=lifespan,
)

# Register rate limiter
app.state.limiter = limiter

# ── CORS Middleware ───────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)


# ── Rate Limit Exceeded Handler ──────────────────
@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
    """Return a clean JSON error when rate limit is exceeded."""
    return JSONResponse(
        status_code=429,
        content={
            "success": False,
            "message": "Rate limit exceeded. Please wait before making more requests.",
            "data": None,
        },
    )


# ── Global Exception Handler ─────────────────────
@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    """Catch-all handler so unhandled errors still return structured JSON."""
    logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ProfileResponse(
            success=False,
            message="An unexpected server error occurred.",
            data=None,
        ).model_dump(),
    )


# ── Routes ────────────────────────────────────────

@app.get("/health", tags=["System"])
async def health_check():
    """Lightweight liveness probe."""
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }


@app.post(
    "/analyze",
    response_model=ProfileResponse,
    status_code=status.HTTP_200_OK,
    tags=["Analysis"],
    summary="Analyze a developer profile",
)
@limiter.limit("20/minute")
async def analyze_profile(request: Request, payload: ProfileRequest):
    """
    Full analysis pipeline:
      1. Validate request  (handled by Pydantic model_validator)
      2. Fetch LeetCode + HackerRank data concurrently
      3. Merge into profile_data
      4. Run scoring engine     → score_breakdown + difficulty_analysis
      5. Run risk engine        → risk_flags + severity
      6. Run classification     → category + domain + language
      7. Generate summary       → executive summary text
      8. Map to Pydantic response models
      9. Return structured JSON
    """

    analyzed_platforms: list[str] = []

    logger.info(
        "Analyze request received — leetcode=%s, hackerrank=%s",
        bool(payload.leetcode_url),
        bool(payload.hackerrank_url),
    )

    # ── Step 2: Fetch platform data concurrently ──
    leetcode_raw: dict | None = None
    hackerrank_raw: dict | None = None

    # Build tasks for concurrent execution
    async def _fetch_leetcode():
        if not payload.leetcode_url:
            return None
        try:
            data = await leetcode_service.fetch_profile(payload.leetcode_url)
            if data is None:
                logger.warning("LeetCode returned no data for %s", payload.leetcode_url)
            return data
        except Exception as lc_err:
            logger.error("LeetCode fetch error: %s", lc_err)
            return None

    async def _fetch_hackerrank():
        if not payload.hackerrank_url:
            return None
        try:
            data = await hackerrank_service.fetch_profile(payload.hackerrank_url)
            if data is None:
                logger.warning("HackerRank returned no data for %s", payload.hackerrank_url)
            return data
        except Exception as hr_err:
            logger.error("HackerRank fetch error: %s", hr_err)
            return None

    # Run concurrently — if one fails the other still succeeds
    leetcode_raw, hackerrank_raw = await asyncio.gather(
        _fetch_leetcode(),
        _fetch_hackerrank(),
    )

    if leetcode_raw is not None:
        analyzed_platforms.append("LeetCode")
    if hackerrank_raw is not None:
        analyzed_platforms.append("HackerRank")

    # Guard: if both platforms returned nothing, fail gracefully
    if leetcode_raw is None and hackerrank_raw is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Could not retrieve data from any platform. Please verify the URLs.",
        )

    # ── Resolve candidate display name ────────────
    display_name = resolve_candidate_name(
        leetcode_data=leetcode_raw,
        hackerrank_data=hackerrank_raw,
    )
    logger.info("Resolved candidate name: '%s'", display_name)

    # ── Identity analysis ─────────────────────────
    identity_info = analyze_identity(
        leetcode_data=leetcode_raw,
        hackerrank_data=hackerrank_raw,
    )
    identity_status = identity_info["identity_status"]
    logger.info(
        "Identity status: %s (confidence=%d)",
        identity_status,
        identity_info["confidence_score"],
    )

    # ── Build platform metrics (always) ───────────
    lc_metrics = _build_lc_metrics(leetcode_raw)
    hr_metrics = _build_hr_metrics(hackerrank_raw)

    # ── Profile overview (always) ─────────────────
    profile_overview = ProfileOverview(
        candidate_display_name=display_name,
        analyzed_platforms=analyzed_platforms,
        analysis_timestamp=datetime.now(timezone.utc).isoformat(),
    )

    # ── Identity overview (always) ────────────────
    # Map raw confidence score (0-100) to label
    conf_score = identity_info["confidence_score"]
    if conf_score >= 80:
        conf_label = "High"
    elif conf_score >= 50:
        conf_label = "Medium"
    else:
        conf_label = "Low"

    primary_name = identity_info["primary_name"]
    secondary_name = identity_info.get("secondary_name")

    # Display name logic
    if identity_status == "different":
        final_display_name = f"Comparison: {primary_name} vs {secondary_name or 'Unknown'}"
    else:
        final_display_name = display_name

    identity_obj = IdentityOverview(
        identity_status=identity_info["identity_status"],
        confidence_score=conf_score,
        name_confidence=conf_label,
        display_name=final_display_name,
        primary_name=primary_name,
        secondary_name=secondary_name,
        identity_explanation=identity_info.get("identity_explanation", []),
    )

    # ── Branch on identity status ─────────────────
    if identity_status == "different":
        mode = "comparison"
        analysis_data = _build_comparison_response(
            profile_overview=profile_overview,
            identity=identity_obj,
            lc_metrics=lc_metrics,
            hr_metrics=hr_metrics,
            leetcode_raw=leetcode_raw,
            hackerrank_raw=hackerrank_raw,
        )
    else:
        mode = "single" if identity_status == "single" else "merged"
        analysis_data = _build_merged_response(
            profile_overview=profile_overview,
            identity=identity_obj,
            lc_metrics=lc_metrics,
            hr_metrics=hr_metrics,
            leetcode_raw=leetcode_raw,
            hackerrank_raw=hackerrank_raw,
            analyzed_platforms=analyzed_platforms,
            display_name=display_name,
            mode=mode,
        )

    logger.info("Analysis complete for '%s' (mode=%s)", display_name, mode)

    return ProfileResponse(
        success=True,
        message="Profile analysis completed successfully.",
        data=analysis_data,
    )


# ══════════════════════════════════════════════════
# Response builders — keep main route handler thin
# ══════════════════════════════════════════════════


def _build_lc_metrics(leetcode_raw: dict | None) -> LeetCodeMetrics | None:
    """Map raw LeetCode dict to Pydantic model."""
    if leetcode_raw is None:
        return None
    return LeetCodeMetrics(
        total_solved=leetcode_raw.get("total_solved", 0),
        easy_solved=leetcode_raw.get("easy_solved", 0),
        medium_solved=leetcode_raw.get("medium_solved", 0),
        hard_solved=leetcode_raw.get("hard_solved", 0),
        acceptance_rate=leetcode_raw.get("acceptance_rate", 0.0),
        ranking=leetcode_raw.get("ranking"),
        contribution_points=leetcode_raw.get("contribution_points", 0),
        reputation=leetcode_raw.get("reputation", 0),
        active_days=leetcode_raw.get("active_days", 0),
        max_streak=leetcode_raw.get("max_streak", 0),
    )


def _build_hr_metrics(hackerrank_raw: dict | None) -> HackerRankMetrics | None:
    """Map raw HackerRank dict to Pydantic model."""
    if hackerrank_raw is None:
        return None
    hr_skill_names = []
    for s in hackerrank_raw.get("skills", []):
        if isinstance(s, dict):
            hr_skill_names.append(s.get("skill", ""))
        elif isinstance(s, str):
            hr_skill_names.append(s)
    return HackerRankMetrics(
        badges_count=hackerrank_raw.get("total_badges", 0),
        certificates_count=hackerrank_raw.get("certificates_count", 0),
        total_challenges_solved=hackerrank_raw.get("total_challenges_solved", 0),
        followers_count=hackerrank_raw.get("followers_count", 0),
        skills=[s for s in hr_skill_names if s],
    )


def _run_engines(
    profile_data: dict,
) -> tuple[dict, dict, dict, dict]:
    """Run scoring → risk → classification → summary engines. Returns 4 result dicts."""
    try:
        score_result = scoring_engine.calculate_score(profile_data)
    except Exception as e:
        logger.error("Scoring engine failed: %s", e)
        score_result = {"score_breakdown": {}, "difficulty_analysis": {}}

    overall_score = score_result.get("score_breakdown", {}).get("overall_score", 0.0)

    try:
        risk_result = risk_engine.evaluate_risk(profile_data)
    except Exception as e:
        logger.error("Risk engine failed: %s", e)
        risk_result = {"risk_flags": [], "severity_level": "low"}

    try:
        classification_result = classification_engine.classify(
            profile_data, overall_score=overall_score
        )
    except Exception as e:
        logger.error("Classification engine failed: %s", e)
        classification_result = {
            "category": "Unknown",
            "dominant_domain": "Unknown",
            "language_specialization": "Not Detected",
        }

    try:
        summary_result = summary_engine.generate_summary(
            profile_data,
            overall_score=overall_score,
            category=classification_result.get("category"),
            dominant_domain=classification_result.get("dominant_domain"),
            language=classification_result.get("language_specialization"),
        )
    except Exception as e:
        logger.error("Summary engine failed: %s", e)
        summary_result = {"summary_text": "Summary could not be generated."}

    return score_result, risk_result, classification_result, summary_result


def _map_engine_results(
    score_result: dict, risk_result: dict, classification_result: dict, summary_result: dict,
) -> tuple[DifficultyAnalysis, ScoreBreakdown, RiskIndicators, Classification, ExecutiveSummary]:
    """Convert raw engine dicts into Pydantic models."""
    da = score_result.get("difficulty_analysis", {})
    sb = score_result.get("score_breakdown", {})

    return (
        DifficultyAnalysis(
            easy_ratio=da.get("easy_ratio", 0.0),
            medium_ratio=da.get("medium_ratio", 0.0),
            hard_ratio=da.get("hard_ratio", 0.0),
            balance_score=da.get("balance_score", 0.0),
        ),
        ScoreBreakdown(
            overall_score=sb.get("overall_score", 0.0),
            problem_score=sb.get("problem_score", 0.0),
            competitive_score=sb.get("competitive_score", 0.0),
            skill_score=sb.get("skill_score", 0.0),
            activity_score=sb.get("activity_score", 0.0),
            badge_score=sb.get("badge_score", 0.0),
        ),
        RiskIndicators(
            risk_flags=risk_result.get("risk_flags", []),
            severity_level=risk_result.get("severity_level", "low"),
        ),
        Classification(
            category=classification_result.get("category", "Unknown"),
            dominant_domain=classification_result.get("dominant_domain", "Unknown"),
            language_specialization=classification_result.get("language_specialization", "Not Detected"),
        ),
        ExecutiveSummary(
            summary_text=summary_result.get("summary_text", ""),
        ),
    )


def _build_merged_response(
    *,
    profile_overview: ProfileOverview,
    identity: IdentityOverview,
    lc_metrics: LeetCodeMetrics | None,
    hr_metrics: HackerRankMetrics | None,
    leetcode_raw: dict | None,
    hackerrank_raw: dict | None,
    analyzed_platforms: list[str],
    display_name: str,
    mode: str,
) -> AnalysisData:
    """Standard merged / single analysis pipeline."""
    profile_data = {
        "candidate_name": display_name,
        "leetcode": leetcode_raw,
        "hackerrank": hackerrank_raw,
        "analyzed_platforms": analyzed_platforms,
    }
    score_result, risk_result, cls_result, sum_result = _run_engines(profile_data)
    diff_analysis, score_breakdown, risk_ind, classification, exec_summary = _map_engine_results(
        score_result, risk_result, cls_result, sum_result
    )

    # ── Recommendation + score composition ────────
    hard_solved = (leetcode_raw or {}).get("hard_solved", 0) or 0
    rec_dict = generate_recommendation(
        overall_score=score_breakdown.overall_score,
        risk_level=risk_ind.severity_level,
        hard_solved=hard_solved,
        identity_confidence=identity.confidence_score,
    )
    recommendation = HiringRecommendation(**rec_dict)

    comp_dict = generate_breakdown(leetcode_raw, hackerrank_raw)
    score_composition = ScoreComposition(**comp_dict)

    return AnalysisData(
        mode=mode,
        identity=identity,
        profile_overview=profile_overview,
        overall_score=score_breakdown.overall_score,
        leetcode_metrics=lc_metrics,
        hackerrank_metrics=hr_metrics,
        difficulty_analysis=diff_analysis,
        score_breakdown=score_breakdown,
        risk_analysis=risk_ind,
        classification=classification,
        executive_summary=exec_summary,
        recommendation=recommendation,
        score_composition=score_composition,
    )


def _build_comparison_response(
    *,
    profile_overview: ProfileOverview,
    identity: IdentityOverview,
    lc_metrics: LeetCodeMetrics | None,
    hr_metrics: HackerRankMetrics | None,
    leetcode_raw: dict | None,
    hackerrank_raw: dict | None,
) -> AnalysisData:
    """Comparison mode: run engines independently per platform, do NOT merge."""

    # ── LeetCode-only analysis ────────────────────
    lc_profile = {
        "candidate_name": identity.primary_name,
        "leetcode": leetcode_raw,
        "hackerrank": None,
        "analyzed_platforms": ["LeetCode"],
    }
    lc_score, lc_risk, lc_cls, lc_sum = _run_engines(lc_profile)
    _, lc_sb, lc_ri, lc_cl, lc_es = _map_engine_results(lc_score, lc_risk, lc_cls, lc_sum)
    lc_da_obj = DifficultyAnalysis(
        easy_ratio=lc_score.get("difficulty_analysis", {}).get("easy_ratio", 0.0),
        medium_ratio=lc_score.get("difficulty_analysis", {}).get("medium_ratio", 0.0),
        hard_ratio=lc_score.get("difficulty_analysis", {}).get("hard_ratio", 0.0),
        balance_score=lc_score.get("difficulty_analysis", {}).get("balance_score", 0.0),
    )

    # ── HackerRank-only analysis ──────────────────
    hr_profile = {
        "candidate_name": identity.secondary_name or "Unknown",
        "leetcode": None,
        "hackerrank": hackerrank_raw,
        "analyzed_platforms": ["HackerRank"],
    }
    hr_score, hr_risk, hr_cls, hr_sum = _run_engines(hr_profile)
    _, hr_sb, hr_ri, hr_cl, hr_es = _map_engine_results(hr_score, hr_risk, hr_cls, hr_sum)

    # ── Recommendation + score composition (use merged view of both) ──
    merged_profile = {
        "candidate_name": identity.primary_name,
        "leetcode": leetcode_raw,
        "hackerrank": hackerrank_raw,
        "analyzed_platforms": ["LeetCode", "HackerRank"],
    }
    merged_score, merged_risk, _, _ = _run_engines(merged_profile)
    merged_overall = merged_score.get("score_breakdown", {}).get("overall_score", 0.0)
    merged_severity = merged_risk.get("severity_level", "low")
    hard_solved = (leetcode_raw or {}).get("hard_solved", 0) or 0

    rec_dict = generate_recommendation(
        overall_score=merged_overall,
        risk_level=merged_severity,
        hard_solved=hard_solved,
        identity_confidence=identity.confidence_score,
    )
    recommendation = HiringRecommendation(**rec_dict)
    comp_dict = generate_breakdown(leetcode_raw, hackerrank_raw)
    score_composition = ScoreComposition(**comp_dict)

    # Use LeetCode results as default top-level (primary platform)
    return AnalysisData(
        mode="comparison",
        identity=identity,
        profile_overview=profile_overview,
        overall_score=lc_sb.overall_score,
        leetcode_metrics=lc_metrics,
        hackerrank_metrics=hr_metrics,
        difficulty_analysis=lc_da_obj,
        score_breakdown=lc_sb,
        risk_analysis=lc_ri,
        classification=lc_cl,
        executive_summary=lc_es,
        recommendation=recommendation,
        score_composition=score_composition,
        # Comparison-specific per-platform results
        lc_score_breakdown=lc_sb,
        hr_score_breakdown=hr_sb,
        lc_classification=lc_cl,
        hr_classification=hr_cl,
        lc_risk_analysis=lc_ri,
        hr_risk_analysis=hr_ri,
        lc_executive_summary=lc_es,
        hr_executive_summary=hr_es,
    )


# ══════════════════════════════════════════════════
# Bulk Analysis Endpoint
# ══════════════════════════════════════════════════

_BULK_SEMAPHORE = asyncio.Semaphore(5)


@app.post(
    "/analyze-bulk",
    response_model=BulkResponse,
    status_code=status.HTTP_200_OK,
    tags=["Analysis"],
    summary="Analyze multiple developer profiles from a CSV file",
)
@limiter.limit("5/minute")
async def analyze_bulk(request: Request, file: UploadFile = File(...)):
    """
    Bulk analysis pipeline:
      1. Validate CSV upload
      2. Parse rows with DictReader
      3. Process each row concurrently (semaphore-limited)
      4. Return aggregated BulkResponse
    """

    # ── Validate file type ────────────────────────
    if file.content_type not in (
        "text/csv",
        "application/vnd.ms-excel",
        "application/octet-stream",
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type '{file.content_type}'. Please upload a CSV file.",
        )

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must have a .csv extension.",
        )

    # ── Read and parse CSV ────────────────────────
    try:
        raw_bytes = await file.read()
        text = raw_bytes.decode("utf-8-sig")  # handles BOM
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read CSV file: {e}",
        )

    reader = csv.DictReader(io.StringIO(text))

    # Normalize headers (strip whitespace, lowercase)
    if reader.fieldnames:
        reader.fieldnames = [f.strip().lower() for f in reader.fieldnames]

    rows: list[dict] = []
    for raw_row in reader:
        row = {k.strip().lower(): (v.strip() if v else "") for k, v in raw_row.items()}
        lc_url = row.get("leetcode_url", "")
        hr_url = row.get("hackerrank_url", "")
        if lc_url or hr_url:
            rows.append(row)

    if not rows:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV contains no valid rows. Each row needs at least one platform URL.",
        )

    logger.info("Bulk upload: %d valid rows parsed from '%s'", len(rows), file.filename)

    # ── Process rows concurrently ─────────────────
    async def _process_row(idx: int, row: dict) -> BulkSummary:
        async with _BULK_SEMAPHORE:
            return await _analyze_single_row(idx, row)

    tasks = [_process_row(i + 1, row) for i, row in enumerate(rows)]
    results: list[BulkSummary] = await asyncio.gather(*tasks)

    processed = sum(1 for r in results if r.error is None)
    failed = sum(1 for r in results if r.error is not None)

    # ── Assign rankings ──────────────────────────
    from app.engines.ranking_engine import assign_rankings

    ranked_dicts = [r.model_dump() for r in results]
    ranked_dicts = assign_rankings(ranked_dicts)
    ranked_results = [BulkSummary(**d) for d in ranked_dicts]

    return BulkResponse(
        success=True,
        total_rows=len(rows),
        processed=processed,
        failed=failed,
        results=ranked_results,
    )


# ══════════════════════════════════════════════════
# Excel Export Endpoint (Bulk)
# ══════════════════════════════════════════════════

from pydantic import BaseModel as _PydanticBase


class _ExcelExportPayload(_PydanticBase):
    results: list[dict]


@app.post("/export-bulk-excel", tags=["Export"])
async def export_bulk_excel(payload: _ExcelExportPayload):
    """Generate a downloadable Excel file from bulk results. No database."""
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="openpyxl is not installed. Run: pip install openpyxl",
        )

    wb = Workbook()
    ws = wb.active
    ws.title = "DevScope Bulk Results"

    headers = [
        "Rank", "Display Label", "Score", "Percentile", "Badge",
        "Risk", "Identity Confidence", "Recommendation",
    ]
    header_font = Font(bold=True, color="FFFFFF", size=11)
    header_fill = PatternFill(start_color="4F46E5", end_color="4F46E5", fill_type="solid")
    thin_border = Border(
        bottom=Side(style="thin", color="CCCCCC"),
    )

    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    for row_idx, result in enumerate(payload.results, 2):
        ws.cell(row=row_idx, column=1, value=result.get("rank", 0))
        ws.cell(row=row_idx, column=2, value=result.get("display_label", ""))
        ws.cell(row=row_idx, column=3, value=result.get("overall_score", 0.0))
        ws.cell(row=row_idx, column=4, value=result.get("percentile", 0))
        ws.cell(row=row_idx, column=5, value=result.get("badge", ""))
        ws.cell(row=row_idx, column=6, value=result.get("risk_level", ""))
        ws.cell(row=row_idx, column=7, value=result.get("confidence_score", 0))
        ws.cell(row=row_idx, column=8, value=result.get("recommendation", ""))
        for col_idx in range(1, 9):
            ws.cell(row=row_idx, column=col_idx).border = thin_border

    # Auto-width columns
    for col_idx in range(1, 9):
        max_len = max(
            len(str(ws.cell(row=r, column=col_idx).value or ""))
            for r in range(1, ws.max_row + 1)
        )
        ws.column_dimensions[ws.cell(row=1, column=col_idx).column_letter].width = max(max_len + 4, 12)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=devscope_bulk_results.xlsx"},
    )


# ══════════════════════════════════════════════════
# PDF Export Endpoint (Individual)
# ══════════════════════════════════════════════════


class _PDFExportPayload(_PydanticBase):
    candidate_name: str = "Unknown Candidate"
    overall_score: float = 0.0
    risk_level: str = "low"
    identity_status: str = "single"
    badge: str = ""
    recommendation: str = "Consider"
    recommendation_summary: str = ""
    score_composition: dict = {}


@app.post("/export-candidate-pdf", tags=["Export"])
async def export_candidate_pdf(payload: _PDFExportPayload):
    """Generate a downloadable PDF report for a single candidate. No database."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib import colors
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="reportlab is not installed. Run: pip install reportlab",
        )

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=40, bottomMargin=40)
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "DevScopeTitle", parent=styles["Title"],
        fontSize=22, textColor=colors.HexColor("#4F46E5"), spaceAfter=20,
    )
    heading_style = ParagraphStyle(
        "DevScopeHeading", parent=styles["Heading2"],
        fontSize=14, textColor=colors.HexColor("#1E293B"), spaceBefore=18, spaceAfter=8,
    )
    body_style = styles["BodyText"]

    elements = []

    # Title
    elements.append(Paragraph("DevScope — Candidate Report", title_style))
    elements.append(Spacer(1, 8))

    # Core Info Table
    core_data = [
        ["Candidate", payload.candidate_name],
        ["Overall Score", f"{payload.overall_score:.1f} / 100"],
        ["Risk Level", payload.risk_level.capitalize()],
        ["Identity Status", payload.identity_status.capitalize()],
        ["Badge", payload.badge or "N/A"],
        ["Recommendation", payload.recommendation],
    ]
    core_table = Table(core_data, colWidths=[160, 320])
    core_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 11),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("PADDING", (0, 0), (-1, -1), 8),
    ]))
    elements.append(core_table)

    # Recommendation Summary
    if payload.recommendation_summary:
        elements.append(Paragraph("Recommendation Summary", heading_style))
        elements.append(Paragraph(payload.recommendation_summary, body_style))

    # Score Composition
    if payload.score_composition:
        elements.append(Paragraph("Score Composition", heading_style))
        comp_data = [
            ["Component", "Weight (%)"],
            ["Problem Solving", f"{payload.score_composition.get('problem_solving_weight', 0):.1f}%"],
            ["Contest / Competitive", f"{payload.score_composition.get('contest_weight', 0):.1f}%"],
            ["Consistency", f"{payload.score_composition.get('consistency_weight', 0):.1f}%"],
            ["Risk Penalty", f"{payload.score_composition.get('risk_penalty', 0):.1f}%"],
        ]
        comp_table = Table(comp_data, colWidths=[240, 240])
        comp_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4F46E5")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 10),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        elements.append(comp_table)

    # Footer
    elements.append(Spacer(1, 30))
    footer_style = ParagraphStyle(
        "Footer", parent=styles["Normal"],
        fontSize=8, textColor=colors.HexColor("#94A3B8"),
    )
    elements.append(Paragraph(
        f"Generated by DevScope • {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        footer_style,
    ))

    doc.build(elements)
    buf.seek(0)

    safe_name = payload.candidate_name.replace(" ", "_")[:30]
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=devscope_{safe_name}.pdf"},
    )


async def _analyze_single_row(row_num: int, row: dict) -> BulkSummary:
    """Process a single CSV row through the full analysis pipeline."""

    lc_url = row.get("leetcode_url", "").strip()
    hr_url = row.get("hackerrank_url", "").strip()

    try:
        # ── Fetch platform data ───────────────────
        leetcode_raw: dict | None = None
        hackerrank_raw: dict | None = None

        async def _fetch_lc():
            if not lc_url:
                return None
            try:
                return await leetcode_service.fetch_profile(lc_url)
            except Exception as e:
                logger.warning("Row %d: LC fetch failed: %s", row_num, e)
                return None

        async def _fetch_hr():
            if not hr_url:
                return None
            try:
                return await hackerrank_service.fetch_profile(hr_url)
            except Exception as e:
                logger.warning("Row %d: HR fetch failed: %s", row_num, e)
                return None

        leetcode_raw, hackerrank_raw = await asyncio.gather(_fetch_lc(), _fetch_hr())

        if leetcode_raw is None and hackerrank_raw is None:
            return BulkSummary(
                row=row_num,
                display_label="Unknown Candidate",
                mode="single",
                identity_status="single",
                confidence_score=0,
                overall_score=0.0,
                risk_level="low",
                error="Could not retrieve data from any platform.",
            )

        # ── Identity analysis ─────────────────────
        analyzed_platforms: list[str] = []
        if leetcode_raw:
            analyzed_platforms.append("LeetCode")
        if hackerrank_raw:
            analyzed_platforms.append("HackerRank")

        display_name = resolve_candidate_name(
            leetcode_data=leetcode_raw,
            hackerrank_data=hackerrank_raw,
        )

        identity_info = analyze_identity(
            leetcode_data=leetcode_raw,
            hackerrank_data=hackerrank_raw,
        )
        identity_status = identity_info["identity_status"]

        # ── Build display label and identity object ──
        conf_score = identity_info["confidence_score"]
        if conf_score >= 80:
            conf_label = "High"
        elif conf_score >= 50:
            conf_label = "Medium"
        else:
            conf_label = "Low"

        primary_name = identity_info["primary_name"]
        secondary_name = identity_info.get("secondary_name")

        if identity_status == "different":
            lc_label = primary_name or "Unknown"
            hr_label = secondary_name or "Unknown"
            final_display_name = f"Comparison: {lc_label} vs {hr_label}"
            display_label = final_display_name
        else:
            final_display_name = display_name
            display_label = display_name

        identity_obj = IdentityOverview(
            identity_status=identity_info["identity_status"],
            confidence_score=conf_score,
            name_confidence=conf_label,
            display_name=final_display_name,
            primary_name=primary_name,
            secondary_name=secondary_name,
            identity_explanation=identity_info.get("identity_explanation", []),
        )

        # ── Build metrics ─────────────────────────
        lc_metrics = _build_lc_metrics(leetcode_raw)
        hr_metrics = _build_hr_metrics(hackerrank_raw)

        profile_overview = ProfileOverview(
            candidate_display_name=display_name,
            analyzed_platforms=analyzed_platforms,
            analysis_timestamp=datetime.now(timezone.utc).isoformat(),
        )

        # ── Build full analysis ───────────────────
        if identity_status == "different":
            mode = "comparison"
            analysis_data = _build_comparison_response(
                profile_overview=profile_overview,
                identity=identity_obj,
                lc_metrics=lc_metrics,
                hr_metrics=hr_metrics,
                leetcode_raw=leetcode_raw,
                hackerrank_raw=hackerrank_raw,
            )
        else:
            mode = "single" if identity_status == "single" else "merged"
            analysis_data = _build_merged_response(
                profile_overview=profile_overview,
                identity=identity_obj,
                lc_metrics=lc_metrics,
                hr_metrics=hr_metrics,
                leetcode_raw=leetcode_raw,
                hackerrank_raw=hackerrank_raw,
                analyzed_platforms=analyzed_platforms,
                display_name=display_name,
                mode=mode,
            )

        overall_score = analysis_data.overall_score
        risk_level = analysis_data.risk_analysis.severity_level

        logger.info(
            "Row %d: '%s' → mode=%s, score=%.1f",
            row_num, display_label, mode, overall_score,
        )

        # Extract recommendation verdict for summary table
        rec_verdict = "Consider"
        if analysis_data.recommendation:
            rec_verdict = analysis_data.recommendation.hire_recommendation

        return BulkSummary(
            row=row_num,
            display_label=display_label,
            mode=mode,
            identity_status=identity_status,
            confidence_score=identity_info["confidence_score"],
            overall_score=overall_score,
            risk_level=risk_level,
            recommendation=rec_verdict,
            analysis_data=analysis_data,
        )

    except Exception as e:
        logger.error("Row %d failed: %s", row_num, e, exc_info=True)
        return BulkSummary(
            row=row_num,
            display_label=str(row.get("leetcode_url", "") or row.get("hackerrank_url", "") or "Unknown"),
            mode="single",
            identity_status="single",
            confidence_score=0,
            overall_score=0.0,
            risk_level="low",
            error=str(e),
        )
