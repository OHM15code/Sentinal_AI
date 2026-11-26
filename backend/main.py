from datetime import datetime
import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .models import (
    IncidentInput,
    PredictionResponse,
    KeypointsResponse,
    PredictionExplanation,
    PredictionWithKeypointsResponse,
    ChatMessage,
    ChatRequest,
    ChatResponse,
    LegalGuidanceRequest,
    ChatHistoryResponse,
    ClearChatResponse,
    ComplaintGenerateRequest,
    ComplaintGenerateResponse,
    ComplaintRefineRequest,
    ComplaintRefineResponse,
    ComplaintPdfRequest,
    ComplaintTemplateInfo,
    EvidenceFileItem,
    OverviewKPIResponse,
    PaginatedIncidentsResponse,
    HeatmapResponse,
    HotspotsResponse,
    TrendsResponse,
    CategoryDistributionResponse,
    TemporalAnalysisResponse,
    LocationIntelligenceResponse,
    LocationAIAnalysisRequest,
    LocationAIAnalysisResponse,
    CSVPreviewResponse,
    CSVImportCommitRequest,
    CSVImportCommitResponse,
    RecordIncidentRequest,
)
from .classifier import classifier_service
from .llm_service import extract_incident_keypoints, explain_prediction
from .legal_service import (
    get_initial_legal_guidance,
    handle_user_chat,
    get_session_history,
    clear_session_history,
)
from .complaint_service import (
    MAX_EVIDENCE_BYTES,
    build_complaint_pdf,
    generate_structured_complaint,
    get_complaint_templates,
    refine_complaint_section,
    validate_and_index_evidence,
)
from .crime_analytics_service import (
    MAX_CSV_BYTES,
    clear_demonstration_data,
    commit_csv_import,
    compute_category_distribution,
    compute_temporal_analysis,
    ensure_db_initialized,
    get_filter_options,
    get_paginated_incidents,
    preview_csv_import,
    query_filtered_incidents,
    record_sentinel_incident,
    restore_demonstration_data,
)
from .geospatial_service import compute_geographical_patterns
from .hotspot_detection_service import compute_kde_heatmap, detect_hotspots
from .crime_trend_service import analyze_crime_trends
from .location_intelligence_service import (
    analyze_location_with_ai,
    get_location_intelligence,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("backend_api")

# Silence noisy third-party HTTP loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan: Load model weights and scikit-learn artifacts at startup.
    """
    logger.info("Starting up FastAPI Crime Classification & LLM Service...")
    try:
        classifier_service.load_artifacts()
        logger.info("Successfully loaded ML model and preprocessing artifacts.")
    except Exception as e:
        logger.error(f"Failed to load ML artifacts during startup: {e}")
    try:
        ensure_db_initialized()
        logger.info("Crime Intelligence SQLite data store initialized.")
    except Exception as e:
        logger.error(f"Failed to initialize Crime Intelligence store: {e}")
    yield
    logger.info("Shutting down Crime Classification Service...")


app = FastAPI(
    title="Chicago Crime Prediction & LLM Keypoints API",
    description=(
        "Hybrid DistilBERT + Structured MLP single-category crime classification backend "
        "with an LLM keypoints extraction and decision explanation system."
    ),
    version="1.1.0",
    lifespan=lifespan,
)

# CORS middleware for cross-origin requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["General"])
async def root():
    return {
        "status": "online",
        "service": "Crime Single-Category Prediction & LLM Keypoints API",
        "version": "1.1.0",
        "docs_url": "/docs",
        "endpoints": {
            "predict": "POST /predict",
            "extract_keypoints": "POST /extract-keypoints",
            "explain": "POST /explain",
            "predict_and_explain": "POST /predict-and-explain",
            "classes": "GET /classes",
            "health": "GET /health",
            "legal_guidance": "POST /api/legal-guidance",
            "chat": "POST /api/chat",
            "chat_history": "GET /api/chat/history",
            "chat_clear": "POST /api/chat/clear",
            "complaint_templates": "GET /api/complaint/templates",
            "complaint_upload_evidence": "POST /api/complaint/upload-evidence",
            "complaint_generate": "POST /api/complaint/generate",
            "complaint_refine": "POST /api/complaint/refine",
            "complaint_download_pdf": "POST /api/complaint/download-pdf",
            "crime_overview": "GET /api/crime-analytics/overview",
            "crime_incidents": "GET /api/crime-analytics/incidents",
            "crime_heatmap": "GET /api/crime-analytics/heatmap",
            "crime_hotspots": "GET /api/crime-analytics/hotspots",
            "crime_trends": "GET /api/crime-analytics/trends",
            "crime_categories": "GET /api/crime-analytics/category-distribution",
            "crime_temporal": "GET /api/crime-analytics/temporal-analysis",
            "crime_location_detail": "GET /api/crime-analytics/location/{location_id}",
            "crime_location_analysis": "POST /api/crime-analytics/location-analysis",
        }
    }


@app.get("/health", tags=["General"])
async def health_check():
    return {
        "status": "healthy",
        "model_loaded": classifier_service.is_loaded,
        "device": str(classifier_service.device),
        "total_classes": len(classifier_service.class_names),
    }


@app.get("/classes", response_model=List[str], tags=["Inference"])
async def get_crime_classes():
    """Return list of all 29 supported primary crime categories."""
    if not classifier_service.is_loaded:
        classifier_service.load_artifacts()
    return classifier_service.class_names


@app.post("/predict", response_model=PredictionResponse, tags=["Inference"])
async def predict_crime_type(incident: IncidentInput):
    """
    Predict the single primary crime category and its confidence score from incident features
    using the trained Hybrid DistilBERT + Structured MLP model.
    """
    try:
        return classifier_service.predict(incident)
    except Exception as e:
        logger.error(f"Prediction error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Inference execution failed: {str(e)}",
        )


@app.post("/extract-keypoints", response_model=KeypointsResponse, tags=["LLM Analysis"])
async def extract_keypoints(incident: IncidentInput):
    """
    Extract incident keypoints in good structured form:
      - Executive summary & bulleted key takeaways
      - Modality, environmental context, and domestic relationship dynamics
      - Formatted markdown report for frontend/dashboard presentation
    """
    try:
        return await extract_incident_keypoints(incident)
    except Exception as e:
        logger.error(f"Keypoint extraction error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Keypoint extraction failed: {str(e)}",
        )


@app.post("/explain", response_model=PredictionExplanation, tags=["LLM Analysis"])
async def explain_model_prediction(incident: IncidentInput):
    """
    Run the prediction model and generate a clear LLM explanation of WHY this specific
    crime category was predicted from the incident attributes.
    """
    try:
        prediction = classifier_service.predict(incident)
        return await explain_prediction(incident, prediction)
    except Exception as e:
        logger.error(f"Explanation error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Explanation generation failed: {str(e)}",
        )


@app.post(
    "/predict-and-explain",
    response_model=PredictionWithKeypointsResponse,
    tags=["Composite Analysis"],
)
async def predict_and_explain(incident: IncidentInput):
    """
    Unified Endpoint:
      1. Predicts the single primary crime category and confidence score.
      2. Generates an LLM decision explanation detailing why this category was predicted.
      3. Extracts categorized keypoints and contextual signals.
      4. Returns a synthesized, pre-rendered Markdown report for immediate rich UI display.
    """
    try:
        prediction = classifier_service.predict(incident)
        keypoints = await extract_incident_keypoints(incident)
        explanation = await explain_prediction(incident, prediction)

        combined_report = (
            f"# Incident Classification & Intelligence Report\n\n"
            f"{explanation.formatted_explanation}\n\n"
            f"---\n\n"
            f"{keypoints.formatted_report}"
        )

        return PredictionWithKeypointsResponse(
            prediction=prediction,
            explanation=explanation,
            keypoints=keypoints,
            formatted_report=combined_report,
        )
    except Exception as e:
        logger.error(f"Composite prediction and explanation error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Composite execution failed: {str(e)}",
        )


# ═══════════════════════════════════════════════════════════════════════════
#  AI-POWERED INDIAN LEGAL ASSISTANCE CHATBOT ENDPOINTS
#  Primary Model: kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2
# ═══════════════════════════════════════════════════════════════════════════

@app.post(
    "/api/legal-guidance",
    response_model=ChatResponse,
    tags=["Legal Assistant"],
    summary="Generate initial Indian legal guidance based on predicted crime",
)
@app.post("/legal-guidance", response_model=ChatResponse, include_in_schema=False)
async def legal_guidance_endpoint(request: LegalGuidanceRequest):
    """
    Generate contextual Indian legal guidance based on the predicted crime category
    and incident attributes (provisions under BNS, BNSS, BSA, IT Act, reporting steps).
    """
    try:
        return await get_initial_legal_guidance(request)
    except Exception as e:
        logger.error(f"Legal guidance generation error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Legal guidance generation failed: {str(e)}",
        )


@app.post(
    "/api/chat",
    response_model=ChatResponse,
    tags=["Legal Assistant"],
    summary="Chat with AI Indian Legal Assistant",
)
@app.post("/chat", response_model=ChatResponse, include_in_schema=False)
async def chat_endpoint(request: ChatRequest):
    """
    Interactive legal consultation chat with context retention and dynamic suggested questions.
    Uses Hugging Face model kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2.
    """
    try:
        return await handle_user_chat(request)
    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Chat processing failed: {str(e)}",
        )


@app.get(
    "/api/chat/history",
    response_model=ChatHistoryResponse,
    tags=["Legal Assistant"],
    summary="Retrieve chat conversation history",
)
@app.get("/chat/history", response_model=ChatHistoryResponse, include_in_schema=False)
async def chat_history_endpoint(session_id: str):
    """
    Retrieve message history for a given session ID.
    """
    history = get_session_history(session_id)
    return ChatHistoryResponse(session_id=session_id, messages=history)


@app.post(
    "/api/chat/clear",
    response_model=ClearChatResponse,
    tags=["Legal Assistant"],
    summary="Clear chat conversation history",
)
@app.post("/chat/clear", response_model=ClearChatResponse, include_in_schema=False)
async def chat_clear_endpoint(session_id: str):
    """
    Clear stored conversation history for a given session ID.
    """
    cleared = clear_session_history(session_id)
    return ClearChatResponse(
        status="cleared" if cleared else "not_found",
        message="Conversation history cleared." if cleared else "No existing session found.",
        session_id=session_id,
    )


# ═══════════════════════════════════════════════════════════════════════════
#  FIR & COMPLAINT GENERATOR ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

@app.get(
    "/api/complaint/templates",
    response_model=List[ComplaintTemplateInfo],
    tags=["Complaint Generator"],
    summary="List available police complaint and FIR request templates",
)
async def complaint_templates_endpoint():
    """Return metadata for the four supported complaint document types."""
    return get_complaint_templates()


@app.post(
    "/api/complaint/upload-evidence",
    response_model=EvidenceFileItem,
    tags=["Complaint Generator"],
    summary="Validate and index supporting evidence upload securely in memory",
)
async def complaint_upload_evidence_endpoint(
    file: UploadFile = File(...),
    category: Optional[str] = Form(default=None),
):
    """
    Validate file type, magic bytes, and size limit; sanitize filename; compute SHA-256.
    Never stores or executes files on disk or exposes evidence publicly.
    """
    try:
        # Read at most MAX_EVIDENCE_BYTES + 1 to enforce cap cleanly without memory exhaustion
        content = await file.read(MAX_EVIDENCE_BYTES + 1)
        if len(content) > MAX_EVIDENCE_BYTES:
            raise ValueError("Uploaded file exceeds maximum allowed size of 5 MB.")
        return validate_and_index_evidence(
            filename=file.filename or "evidence",
            content_bytes=content,
            declared_mime=file.content_type,
            requested_category=category,
        )
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )
    except Exception:
        logger.error("Evidence validation error occurred.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to validate uploaded evidence file.",
        )


@app.post(
    "/api/complaint/generate",
    response_model=ComplaintGenerateResponse,
    tags=["Complaint Generator"],
    summary="Generate a structured formal Indian police complaint / FIR request",
)
async def complaint_generate_endpoint(request: ComplaintGenerateRequest):
    """
    Transform user-provided incident and personal details into a structured formal
    complaint using Sentinel AI's existing legal model without fabricating facts.
    """
    allowed_types = {
        "Police Complaint",
        "FIR Registration Request",
        "Zero FIR Request",
        "General Legal Complaint",
    }
    if request.document_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document_type. Choose Police Complaint, FIR Registration Request, Zero FIR Request, or General Legal Complaint.",
        )
    if request.language.upper() not in {"EN", "HI"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid language. Supported languages: EN, HI.",
        )
    try:
        return await generate_structured_complaint(request)
    except Exception:
        logger.error("Complaint generation error occurred.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Complaint generation failed. Please verify inputs and try again.",
        )


@app.post(
    "/api/complaint/refine",
    response_model=ComplaintRefineResponse,
    tags=["Complaint Generator"],
    summary="Refine or regenerate a selected section or full complaint",
)
async def complaint_refine_endpoint(request: ComplaintRefineRequest):
    """Improve or regenerate a specific complaint section or the entire complaint."""
    try:
        return await refine_complaint_section(request)
    except ValueError as ve:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(ve),
        )
    except Exception:
        logger.error("Complaint refinement error occurred.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Complaint section refinement failed.",
        )


@app.post(
    "/api/complaint/download-pdf",
    tags=["Complaint Generator"],
    summary="Generate and download a formatted A4 PDF of the user-reviewed complaint",
)
async def complaint_download_pdf_endpoint(request: ComplaintPdfRequest):
    """
    Generate an A4 ReportLab PDF (English or Hindi Unicode) from the user-reviewed
    complaint after explicit confirmation.
    """
    if not request.user_confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit user review confirmation is required before downloading the final PDF.",
        )
    try:
        pdf_bytes = build_complaint_pdf(request)
        date_slug = datetime.now().strftime("%Y-%m-%d")
        filename = f"SentinelAI_Complaint_{date_slug}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "no-store",
            },
        )
    except Exception:
        logger.error("Complaint PDF rendering error occurred.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="PDF generation failed.",
        )


# ═══════════════════════════════════════════════════════════════════════════
#  AI CRIME PATTERN & HOTSPOT DETECTION ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════

def _validate_filter_params(
    category: Optional[str],
    state: Optional[str],
    district: Optional[str],
    city: Optional[str],
    start_date: Optional[str],
    end_date: Optional[str],
    time_of_day: Optional[str],
    severity: Optional[str],
    data_mode: str,
) -> dict:
    if data_mode not in {"all", "real_only", "imported_only", "demo_only"}:
        raise HTTPException(status_code=400, detail="Invalid data_mode parameter.")
    if time_of_day and time_of_day.lower() not in {"all", "morning", "afternoon", "evening", "night"}:
        raise HTTPException(status_code=400, detail="Invalid time_of_day filter.")
    if severity and severity.lower() not in {"all", "high", "moderate", "low"}:
        raise HTTPException(status_code=400, detail="Invalid severity filter.")
    for d_label, d_val in [("start_date", start_date), ("end_date", end_date)]:
        if d_val:
            try:
                datetime.strptime(d_val, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=400, detail=f"Invalid {d_label} format (expected YYYY-MM-DD).")
    return {
        "category": category,
        "state": state,
        "district": district,
        "city": city,
        "start_date": start_date,
        "end_date": end_date,
        "time_of_day": None if (time_of_day or "").lower() == "all" else time_of_day,
        "severity": None if (severity or "").lower() == "all" else severity,
        "data_mode": data_mode,
    }


@app.get(
    "/api/crime-analytics/filter-options",
    tags=["Crime Intelligence"],
    summary="Return available filter values and dataset source breakdown",
)
async def crime_filter_options_endpoint():
    return get_filter_options()


@app.get(
    "/api/crime-analytics/overview",
    response_model=OverviewKPIResponse,
    tags=["Crime Intelligence"],
    summary="Dashboard KPIs and geographical summaries",
)
async def crime_overview_endpoint(
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
    eps_km: float = Query(default=3.0, ge=0.2, le=50.0),
    min_samples: int = Query(default=3, ge=2, le=50),
):
    filters = _validate_filter_params(
        category, state, district, city, start_date, end_date, time_of_day, severity, data_mode
    )
    records = query_filtered_incidents(**filters)
    total = len(records)
    has_demo = any(r.get("data_source") == "demonstration" for r in records)

    src_counts = {}
    cat_counts = {}
    for r in records:
        src = r["data_source"]
        src_counts[src] = src_counts.get(src, 0) + 1
        cat = r["crime_category"]
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

    hotspots = detect_hotspots(records, filters=filters, eps_km=eps_km, min_samples=min_samples)
    geo_patterns = compute_geographical_patterns(records)
    trends = analyze_crime_trends(records)

    most_cat = max(cat_counts.items(), key=lambda kv: kv[1]) if cat_counts else ("N/A", 0)
    top_dist = geo_patterns["top_districts"][0] if geo_patterns["top_districts"] else {"district": "N/A", "count": 0}

    return OverviewKPIResponse(
        total_incidents=total,
        active_hotspots=hotspots.total_clusters,
        most_reported_category=most_cat[0],
        most_reported_category_count=most_cat[1],
        highest_incident_district=top_dist["district"],
        highest_incident_district_count=top_dist["count"],
        period_change_pct=trends.last_30_days_change_pct,
        period_change_label=(
            f"Last 30d ({trends.last_30_days_count}) vs Prior 30d ({trends.prev_30_days_count})"
            if total > 0
            else "No records"
        ),
        has_demo_data=has_demo,
        source_breakdown=src_counts,
        top_districts=geo_patterns["top_districts"],
        top_cities=geo_patterns["top_cities"],
        recurring_areas=geo_patterns["recurring_areas"],
    )


@app.get(
    "/api/crime-analytics/incidents",
    response_model=PaginatedIncidentsResponse,
    tags=["Crime Intelligence"],
    summary="Paginated filtered geographical incident records",
)
async def crime_incidents_endpoint(
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
):
    filters = _validate_filter_params(
        category, state, district, city, start_date, end_date, time_of_day, severity, data_mode
    )
    records = query_filtered_incidents(**filters)
    return get_paginated_incidents(records, page=page, page_size=page_size)


@app.get(
    "/api/crime-analytics/heatmap",
    response_model=HeatmapResponse,
    tags=["Crime Intelligence"],
    summary="KDE geographical density surface points",
)
async def crime_heatmap_endpoint(
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
    bandwidth_km: float = Query(default=3.5, ge=0.2, le=50.0),
):
    filters = _validate_filter_params(
        category, state, district, city, start_date, end_date, time_of_day, severity, data_mode
    )
    records = query_filtered_incidents(**filters)
    return compute_kde_heatmap(records, filters=filters, bandwidth_km=bandwidth_km)


@app.get(
    "/api/crime-analytics/hotspots",
    response_model=HotspotsResponse,
    tags=["Crime Intelligence"],
    summary="DBSCAN / HDBSCAN statistical hotspot clustering",
)
async def crime_hotspots_endpoint(
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
    eps_km: float = Query(default=3.0, ge=0.2, le=50.0),
    min_samples: int = Query(default=3, ge=2, le=50),
    algorithm: str = Query(default="dbscan"),
):
    filters = _validate_filter_params(
        category, state, district, city, start_date, end_date, time_of_day, severity, data_mode
    )
    records = query_filtered_incidents(**filters)
    return detect_hotspots(
        records, filters=filters, eps_km=eps_km, min_samples=min_samples, algorithm=algorithm
    )


@app.get(
    "/api/crime-analytics/trends",
    response_model=TrendsResponse,
    tags=["Crime Intelligence"],
    summary="Historical crime trends, moving averages, and Isolation Forest anomaly detection",
)
async def crime_trends_endpoint(
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
):
    filters = _validate_filter_params(
        category, state, district, city, start_date, end_date, time_of_day, severity, data_mode
    )
    records = query_filtered_incidents(**filters)
    return analyze_crime_trends(records)


@app.get(
    "/api/crime-analytics/category-distribution",
    response_model=CategoryDistributionResponse,
    tags=["Crime Intelligence"],
    summary="Category-wise distribution and location variation",
)
async def crime_category_distribution_endpoint(
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
):
    filters = _validate_filter_params(
        category, state, district, city, start_date, end_date, time_of_day, severity, data_mode
    )
    records = query_filtered_incidents(**filters)
    return compute_category_distribution(records)


@app.get(
    "/api/crime-analytics/temporal-analysis",
    response_model=TemporalAnalysisResponse,
    tags=["Crime Intelligence"],
    summary="Hourly, daily, monthly, weekday/weekend, and seasonal distributions",
)
async def crime_temporal_analysis_endpoint(
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
):
    filters = _validate_filter_params(
        category, state, district, city, start_date, end_date, time_of_day, severity, data_mode
    )
    records = query_filtered_incidents(**filters)
    return compute_temporal_analysis(records)


@app.get(
    "/api/crime-analytics/location/{location_id}",
    response_model=LocationIntelligenceResponse,
    tags=["Crime Intelligence"],
    summary="Detailed geospatial statistics for a hotspot cluster or city",
)
async def crime_location_detail_endpoint(
    location_id: str,
    category: Optional[str] = None,
    state: Optional[str] = None,
    district: Optional[str] = None,
    city: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    time_of_day: Optional[str] = None,
    severity: Optional[str] = None,
    data_mode: str = "all",
    eps_km: float = Query(default=3.0, ge=0.2, le=50.0),
    min_samples: int = Query(default=3, ge=2, le=50),
):
    filters = _validate_filter_params(
        category, state, district, city, start_date, end_date, time_of_day, severity, data_mode
    )
    records = query_filtered_incidents(**filters)
    hotspots = detect_hotspots(records, filters=filters, eps_km=eps_km, min_samples=min_samples)
    intel = get_location_intelligence(location_id, records, hotspots)
    if not intel:
        raise HTTPException(status_code=404, detail=f"Location '{location_id}' not found in active dataset.")
    return intel


@app.post(
    "/api/crime-analytics/location-analysis",
    response_model=LocationAIAnalysisResponse,
    tags=["Crime Intelligence"],
    summary="Generate structured AI explanation strictly from computed location statistics",
)
async def crime_location_ai_analysis_endpoint(request: LocationAIAnalysisRequest):
    filters = _validate_filter_params(
        request.category,
        request.state,
        request.district,
        request.city,
        request.start_date,
        request.end_date,
        request.time_of_day,
        request.severity,
        request.data_mode,
    )
    records = query_filtered_incidents(**filters)
    hotspots = detect_hotspots(
        records, filters=filters, eps_km=request.eps_km, min_samples=request.min_samples
    )
    intel = get_location_intelligence(request.location_id, records, hotspots)
    if not intel:
        raise HTTPException(status_code=404, detail=f"Location '{request.location_id}' not found.")
    return await analyze_location_with_ai(intel, hotspots)


@app.post(
    "/api/crime-analytics/import/preview",
    response_model=CSVPreviewResponse,
    tags=["Crime Intelligence"],
    summary="Validate and preview an uploaded historical crime CSV dataset before importing",
)
async def crime_import_preview_endpoint(file: UploadFile = File(...)):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted.")
    try:
        content = await file.read(MAX_CSV_BYTES + 1)
        return preview_csv_import(file.filename or "dataset.csv", content)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.error("CSV preview processing failed.")
        raise HTTPException(status_code=500, detail="Failed to validate CSV dataset.")


@app.post(
    "/api/crime-analytics/import/commit",
    response_model=CSVImportCommitResponse,
    tags=["Crime Intelligence"],
    summary="Commit validated CSV rows without overwriting existing Sentinel AI records",
)
async def crime_import_commit_endpoint(request: CSVImportCommitRequest):
    try:
        return commit_csv_import(request.import_token, dataset_label=request.dataset_label or "imported_csv")
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.error("CSV import commit failed.")
        raise HTTPException(status_code=500, detail="Failed to import dataset.")


@app.post(
    "/api/crime-analytics/records",
    tags=["Crime Intelligence"],
    summary="Persist a sanitized Sentinel AI incident record into geospatial analytics",
)
async def crime_record_incident_endpoint(request: RecordIncidentRequest):
    try:
        return record_sentinel_incident(request)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception:
        logger.error("Failed to record Sentinel incident.")
        raise HTTPException(status_code=500, detail="Failed to save incident record.")


@app.delete(
    "/api/crime-analytics/demo",
    tags=["Crime Intelligence"],
    summary="Clear demonstration records (preserve real and imported datasets)",
)
async def crime_clear_demo_endpoint():
    removed = clear_demonstration_data()
    return {"status": "cleared", "removed_demo_records": removed}


@app.post(
    "/api/crime-analytics/demo/restore",
    tags=["Crime Intelligence"],
    summary="Restore documented Indian demonstration dataset",
)
async def crime_restore_demo_endpoint():
    restored = restore_demonstration_data()
    return {"status": "restored", "inserted_demo_records": restored}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
