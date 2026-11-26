from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class IncidentInput(BaseModel):
    """
    Input schema containing the 8 features required by the crime classification system.
    """
    month: int = Field(..., ge=1, le=12, description="Month of incident (1-12)", examples=[7])
    day_of_week: str = Field(
        ...,
        description="Day of week (e.g. Monday, Tuesday, Wednesday, Thursday, Friday, Saturday, Sunday)",
        examples=["Friday"]
    )
    hour: int = Field(..., ge=0, le=23, description="Hour of occurrence (0-23)", examples=[23])
    latitude: float = Field(..., description="Latitude coordinate", examples=[41.881832])
    longitude: float = Field(..., description="Longitude coordinate", examples=[-87.623177])
    location_description: str = Field(
        ...,
        description="Location descriptor (e.g., STREET, SIDEWALK, APARTMENT, RESIDENCE, RESIDENCE PORCH/HALLWAY, DEPARTMENT STORE)",
        examples=["STREET"]
    )
    domestic: bool = Field(
        default=False,
        description="Whether incident was domestic-related",
        examples=[False]
    )
    description: str = Field(
        ...,
        description="Incident details / secondary description (e.g., SIMPLE, AUTOMOBILE, FORCIBLE ENTRY, OVER $500, FROM BUILDING)",
        examples=["AUTOMOBILE"]
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "month": 7,
                "day_of_week": "Friday",
                "hour": 23,
                "latitude": 41.881832,
                "longitude": -87.623177,
                "location_description": "STREET",
                "domestic": False,
                "description": "AUTOMOBILE"
            }
        }
    )


class PredictionResponse(BaseModel):
    predicted_primary_type: str = Field(..., description="The single predicted primary crime category")
    confidence: float = Field(..., description="Prediction confidence score (0.0 to 1.0)")


class KeypointItem(BaseModel):
    category: str = Field(..., description="Category (e.g. Modality, Temporal, Environmental, Risk)")
    detail: str = Field(..., description="Extracted fact or attribute from the incident")
    influence_on_prediction: str = Field(
        ...,
        description="How this attribute specifically influences the classification"
    )


class KeypointsResponse(BaseModel):
    incident_summary: str = Field(..., description="Executive summary of the incident")
    key_takeaways: List[str] = Field(..., description="Bulleted high-level takeaways in clean readable form")
    keypoints: List[KeypointItem] = Field(..., description="Categorized keypoint factors and their prediction influence")
    detected_modality: str = Field(..., description="Nature or mechanism of the incident (e.g., Property Theft, Physical Violence)")
    environmental_context: str = Field(..., description="Contextual setting of time, day, and location")
    domestic_involvement_analysis: str = Field(..., description="Interpersonal / domestic dynamic evaluation")
    formatted_report: str = Field(..., description="Pre-rendered clean Markdown representation for UI/frontend display")
    provider: str = Field(..., description="LLM provider or engine used")


class PredictionExplanation(BaseModel):
    predicted_primary_type: str = Field(..., description="The predicted primary crime category")
    confidence: float = Field(..., description="Prediction confidence score")
    decision_summary: str = Field(..., description="Clear explanation of why this specific category was predicted")
    primary_contributing_factors: List[str] = Field(..., description="Key drivers from the incident that led to this decision")
    risk_assessment: str = Field(..., description="Severity and public safety risk categorization")
    formatted_explanation: str = Field(..., description="Pre-rendered clean Markdown explanation")
    provider: str = Field(..., description="LLM provider or engine used")


class PredictionWithKeypointsResponse(BaseModel):
    prediction: PredictionResponse
    explanation: PredictionExplanation
    keypoints: KeypointsResponse
    formatted_report: str = Field(..., description="Complete unified Markdown summary combining prediction, rationale, and keypoints")


# ── Legal Assistant Models ────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str = Field(..., description="Role of the sender: 'user', 'assistant', or 'system'")
    content: str = Field(..., description="Message text content")
    timestamp: Optional[str] = Field(default=None, description="ISO timestamp or formatted time string")


class ChatRequest(BaseModel):
    message: str = Field(..., description="The user's question or message", min_length=1)
    predicted_crime: Optional[str] = Field(default=None, description="Current predicted crime category context")
    incident_description: Optional[str] = Field(default=None, description="Description of the incident")
    confidence: Optional[float] = Field(default=None, description="Confidence score of prediction (0.0 - 1.0)")
    history: List[ChatMessage] = Field(default_factory=list, description="Prior conversation messages")
    session_id: Optional[str] = Field(default=None, description="Optional conversation session ID")


class LegalGuidanceRequest(BaseModel):
    predicted_crime: str = Field(..., description="The predicted crime category")
    incident_description: Optional[str] = Field(default="", description="Incident details")
    confidence: Optional[float] = Field(default=None, description="Prediction confidence")
    location_description: Optional[str] = Field(default="", description="Location context")
    domestic: Optional[bool] = Field(default=False, description="Domestic relationship flag")
    session_id: Optional[str] = Field(default=None, description="Session ID")


class ChatResponse(BaseModel):
    answer: str = Field(..., description="AI response text")
    legal_provisions: List[str] = Field(default_factory=list, description="Relevant Indian legal sections (BNS, BNSS, BSA, IT Act)")
    recommended_steps: List[str] = Field(default_factory=list, description="Immediate practical steps")
    suggested_questions: List[str] = Field(default_factory=list, description="Relevant follow-up questions")
    disclaimer: str = Field(
        default="This AI assistant provides general legal information and guidance, not professional legal advice. Crime predictions are not proof of an offence. For advice about your specific situation, consult a qualified lawyer.",
        description="Legal disclaimer"
    )
    model_used: str = Field(default="kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2", description="Primary LLM identifier")
    session_id: Optional[str] = Field(default=None, description="Session ID")


class ChatHistoryResponse(BaseModel):
    session_id: str
    messages: List[ChatMessage]


class ClearChatResponse(BaseModel):
    status: str
    message: str
    session_id: str


# ── FIR & Complaint Generator Models ──────────────────────────────────────

class ComplaintTypeEnum(str):
    POLICE_COMPLAINT = "Police Complaint"
    FIR_REGISTRATION = "FIR Registration Request"
    ZERO_FIR = "Zero FIR Request"
    GENERAL_LEGAL = "General Legal Complaint"


class ComplainantDetails(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    mobile_number: str = Field(..., min_length=7, max_length=20)
    email: Optional[str] = Field(default="", max_length=120)
    residential_address: str = Field(..., min_length=3, max_length=300)
    state: str = Field(..., min_length=2, max_length=80)
    district: str = Field(..., min_length=2, max_length=80)
    city: str = Field(..., min_length=2, max_length=80)


class PoliceStationDetails(BaseModel):
    station_name: str = Field(..., min_length=2, max_length=150)
    district: str = Field(..., min_length=2, max_length=80)
    state: str = Field(..., min_length=2, max_length=80)


class ComplaintIncidentDetails(BaseModel):
    incident_date: str = Field(..., min_length=4, max_length=40)
    incident_time: str = Field(..., min_length=2, max_length=30)
    incident_location: str = Field(..., min_length=3, max_length=250)
    incident_category: str = Field(..., min_length=2, max_length=100)
    detailed_description: str = Field(..., min_length=10, max_length=5000)


class SuspectDetails(BaseModel):
    suspect_name: Optional[str] = Field(default="", max_length=150)
    suspect_description: Optional[str] = Field(default="", max_length=1000)
    known_address: Optional[str] = Field(default="", max_length=300)


class WitnessDetails(BaseModel):
    witness_name: Optional[str] = Field(default="", max_length=120)
    contact_info: Optional[str] = Field(default="", max_length=120)
    witness_description: Optional[str] = Field(default="", max_length=1000)


class EvidenceFileItem(BaseModel):
    filename: str = Field(..., min_length=1, max_length=200)
    category: str = Field(..., description="photograph | pdf | supporting")
    size_bytes: int = Field(..., ge=0)
    mime_type: Optional[str] = Field(default="application/octet-stream")
    sha256: Optional[str] = Field(default="")


class EvidenceDetails(BaseModel):
    evidence_description: Optional[str] = Field(default="", max_length=2000)
    files: List[EvidenceFileItem] = Field(default_factory=list)


class SuggestedLegalProvision(BaseModel):
    section: str = Field(..., description="Statutory section e.g. Section 303(2), BNS 2023")
    reason: str = Field(..., description="Plain-English explanation of why this provision may apply")
    verification_status: str = Field(
        default="Suggested provision — requires verification against final police inquiry & official statute"
    )


class StructuredComplaintSections(BaseModel):
    recipient_police_station: str
    subject: str
    complainant_information: str
    incident_background: str
    detailed_incident_description: str
    chronological_sequence: str
    suspect_information: str
    witness_information: str
    evidence_information: str
    potentially_relevant_legal_provisions: List[SuggestedLegalProvision] = Field(default_factory=list)
    request_for_police_action: str
    declaration: str
    date: str
    place: str
    signature: str


class ComplaintGenerateRequest(BaseModel):
    document_type: str = Field(
        default="Police Complaint",
        description="Police Complaint | FIR Registration Request | Zero FIR Request | General Legal Complaint"
    )
    language: str = Field(default="EN", description="EN or HI")
    complainant: ComplainantDetails
    police_station: PoliceStationDetails
    incident: ComplaintIncidentDetails
    suspect: Optional[SuspectDetails] = Field(default_factory=SuspectDetails)
    witness: Optional[WitnessDetails] = Field(default_factory=WitnessDetails)
    evidence: Optional[EvidenceDetails] = Field(default_factory=EvidenceDetails)
    predicted_crime: Optional[str] = Field(default=None)
    prediction_confidence: Optional[float] = Field(default=None)
    prior_legal_guidance: Optional[str] = Field(default=None)


class ComplaintGenerateResponse(BaseModel):
    document_type: str
    language: str
    sections: StructuredComplaintSections
    legal_accuracy_notice: str
    model_used: str = Field(default="kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2")


class ComplaintRefineRequest(BaseModel):
    document_type: str
    language: str = Field(default="EN")
    section_key: str = Field(..., description="Section field name to refine, or 'all' for complete regeneration")
    current_sections: StructuredComplaintSections
    instruction: Optional[str] = Field(default="", max_length=500)
    original_request: Optional[ComplaintGenerateRequest] = Field(default=None)


class ComplaintRefineResponse(BaseModel):
    section_key: str
    updated_sections: StructuredComplaintSections
    model_used: str = Field(default="kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2")


class ComplaintPdfRequest(BaseModel):
    document_type: str
    language: str = Field(default="EN")
    sections: StructuredComplaintSections
    evidence_files: List[EvidenceFileItem] = Field(default_factory=list)
    evidence_description: Optional[str] = Field(default="")
    user_confirmed: bool = Field(default=False, description="Explicit user review confirmation required")


class ComplaintTemplateInfo(BaseModel):
    id: str
    title: str
    title_hi: str
    subtitle: str
    legal_basis: str
    description: str
    recommended_for: str


# ── AI Crime Pattern & Hotspot Detection Models ───────────────────────────

class IncidentRecordPublic(BaseModel):
    id: int
    crime_category: str
    incident_date: str
    incident_time: str
    month: int
    day_of_week: str
    hour: int
    latitude: float
    longitude: float
    state: str
    district: str
    city: str
    locality: str
    severity: str
    domestic: bool
    description_summary: str
    data_source: str


class PaginatedIncidentsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    has_demo_data: bool
    items: List[IncidentRecordPublic]


class OverviewKPIResponse(BaseModel):
    total_incidents: int
    active_hotspots: int
    most_reported_category: str
    most_reported_category_count: int
    highest_incident_district: str
    highest_incident_district_count: int
    period_change_pct: Optional[float] = None
    period_change_label: str
    has_demo_data: bool
    source_breakdown: dict
    top_districts: List[dict]
    top_cities: List[dict]
    recurring_areas: List[dict]


class HotspotCluster(BaseModel):
    location_id: str
    cluster_label: int
    location_name: str
    state: str
    district: str
    city: str
    centroid_lat: float
    centroid_lon: float
    radius_km: float
    incident_count: int
    density_per_sq_km: float
    concentration_level: str  # "High concentration" | "Moderate concentration" | "Low concentration"
    top_categories: List[dict]
    peak_hours: List[str]
    recent_change_pct: Optional[float] = None
    sample_dates: List[str] = Field(default_factory=list)
    data_sources: List[str] = Field(default_factory=list)


class HotspotsResponse(BaseModel):
    algorithm: str
    eps_km: float
    min_samples: int
    total_incidents_analyzed: int
    clustered_incidents: int
    isolated_noise_count: int
    total_clusters: int
    threshold_explanation: str
    has_demo_data: bool
    clusters: List[HotspotCluster]


class HeatmapPoint(BaseModel):
    latitude: float
    longitude: float
    intensity: float
    crime_category: str
    incident_date: str
    city: str
    district: str
    state: str


class HeatmapResponse(BaseModel):
    bandwidth_km: float
    total_points: int
    max_raw_density: float
    has_demo_data: bool
    points: List[HeatmapPoint]


class CategoryDistItem(BaseModel):
    category: str
    count: int
    percentage: float
    severity: str


class CategoryDistributionResponse(BaseModel):
    total_incidents: int
    has_demo_data: bool
    categories: List[CategoryDistItem]
    location_variation: List[dict]


class TemporalAnalysisResponse(BaseModel):
    total_incidents: int
    has_demo_data: bool
    hourly: List[dict]
    daily: List[dict]
    monthly: List[dict]
    weekday_vs_weekend: dict
    seasonal: List[dict]
    weekday_hour_matrix: List[dict]


class TrendSeriesPoint(BaseModel):
    period: str
    count: int
    moving_avg: float
    is_anomaly: bool = False


class CategoryTrendItem(BaseModel):
    category: str
    current_count: int
    previous_count: int
    change_pct: Optional[float]
    status: str  # "Increasing" | "Decreasing" | "Stable" | "Unusual Activity"


class LocationTrendItem(BaseModel):
    location_label: str
    state: str
    district: str
    current_count: int
    previous_count: int
    change_pct: Optional[float]
    status: str


class TrendsResponse(BaseModel):
    total_incidents: int
    has_demo_data: bool
    reference_end_date: Optional[str]
    last_30_days_count: int
    prev_30_days_count: int
    last_30_days_change_pct: Optional[float]
    current_month_label: Optional[str]
    previous_month_label: Optional[str]
    current_month_count: int
    previous_month_count: int
    monthly_change_pct: Optional[float]
    time_series: List[TrendSeriesPoint]
    category_trends: List[CategoryTrendItem]
    location_trends: List[LocationTrendItem]
    anomalies: List[dict]
    methodology_note: str


class LocationIntelligenceResponse(BaseModel):
    location_id: str
    location_name: str
    state: str
    district: str
    city: str
    centroid_lat: float
    centroid_lon: float
    incident_count: int
    concentration_level: str
    density_per_sq_km: float
    most_frequent_category: str
    category_breakdown: List[dict]
    historical_monthly_distribution: List[dict]
    recent_30d_count: int
    previous_30d_count: int
    recent_change_pct: Optional[float]
    peak_time_periods: List[str]
    nearby_incidents: List[IncidentRecordPublic]
    data_sources: List[str]


class LocationAIAnalysisRequest(BaseModel):
    location_id: str
    category: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    city: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    time_of_day: Optional[str] = None
    severity: Optional[str] = None
    data_mode: str = Field(default="all")
    eps_km: float = Field(default=3.0, ge=0.2, le=50.0)
    min_samples: int = Field(default=3, ge=2, le=50)


class LocationAIAnalysisResponse(BaseModel):
    location_id: str
    location_name: str
    explanation_markdown: str
    verified_statistics: dict
    data_limitations: List[str]
    model_used: str = Field(default="kaushik-harsh-99/Qwen-IndianLegal-Instruct-v2")


class CSVPreviewRow(BaseModel):
    row_number: int
    crime_category: str
    incident_date: str
    incident_time: str
    latitude: float
    longitude: float
    state: str
    district: str
    city: str
    locality: str
    status: str  # "valid" | "duplicate" | "invalid"
    reason: Optional[str] = None


class CSVPreviewResponse(BaseModel):
    filename: str
    total_rows: int
    valid_count: int
    duplicate_count: int
    invalid_count: int
    detected_columns: dict
    preview_rows: List[CSVPreviewRow]
    errors: List[str]
    import_token: str


class CSVImportCommitRequest(BaseModel):
    import_token: str
    dataset_label: Optional[str] = Field(default="imported_csv")


class CSVImportCommitResponse(BaseModel):
    inserted_count: int
    skipped_duplicates: int
    skipped_invalid: int
    data_source: str
    message: str


class RecordIncidentRequest(BaseModel):
    crime_category: str
    incident_date: Optional[str] = None
    incident_time: Optional[str] = None
    month: Optional[int] = Field(default=None, ge=1, le=12)
    day_of_week: Optional[str] = None
    hour: Optional[int] = Field(default=None, ge=0, le=23)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    state: Optional[str] = Field(default="Unknown")
    district: Optional[str] = Field(default="Unknown")
    city: Optional[str] = Field(default="Unknown")
    locality: Optional[str] = Field(default="")
    domestic: bool = False
    description_summary: str = Field(default="")
    data_source: str = Field(default="sentinel_record")


