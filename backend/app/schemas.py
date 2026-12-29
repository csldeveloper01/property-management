from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# -------------------- Auth & User Schemas --------------------

class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(
        default="TENANT",
        pattern="^(PROPERTY_OWNER|TENANT|INSPECTOR|REVIEWER)$",
    )


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    last_login_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserOut


class PropertyAssignmentCreate(BaseModel):
    user_id: int
    assignment_role: str = Field(default="VIEWER", max_length=50)


class PropertyAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    property_id: int
    user_id: int
    user_email: Optional[str] = None
    user_name: Optional[str] = None
    user_role: Optional[str] = None
    assignment_role: str
    created_at: datetime


# -------------------- Investigation Schemas --------------------

class InvestigationCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    description: Optional[str] = None


class InvestigationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    investigation_code: Optional[str] = None
    property_id: int
    title: str
    description: Optional[str] = None
    status: str
    lead_reviewer_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime


# -------------------- Property Schemas --------------------

class PropertyCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200)
    address: str = Field(..., min_length=3, max_length=500)
    property_type: str = Field(default="Apartment", max_length=100)
    description: Optional[str] = None


class PropertyUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=200)
    address: Optional[str] = Field(None, min_length=3, max_length=500)
    property_type: Optional[str] = Field(None, max_length=100)
    description: Optional[str] = None
    status: Optional[str] = Field(None, pattern="^(ACTIVE|ARCHIVED)$")


class PropertyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str
    property_type: str
    description: Optional[str] = None
    status: str
    owner_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    evidence_count: Optional[int] = 0
    claim_count: Optional[int] = 0
    contradiction_count: Optional[int] = 0
    investigation_count: Optional[int] = 0


# -------------------- Extraction Schemas --------------------

class ExtractionResultOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_id: int
    extraction_method: str
    status: str
    raw_text: Optional[str] = None
    reviewed_text: Optional[str] = None
    candidate_dates: Optional[List[Dict[str, Any]]] = None
    damage_mentions: Optional[List[str]] = None
    image_metadata: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    is_user_provided: bool
    extracted_at: datetime
    provider_name: Optional[str] = None
    model_name: Optional[str] = None
    document_summary: Optional[str] = None
    structured_payload: Optional[Dict[str, Any]] = None
    ocr_used: Optional[bool] = False
    ocr_limitations: Optional[str] = None
    cv_status: Optional[str] = "UNAVAILABLE"
    machine_confidence_note: Optional[str] = None
    human_review_status: Optional[str] = "PENDING_REVIEW"


# -------------------- Evidence Schemas --------------------

class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_code: Optional[str] = None
    property_id: int
    investigation_id: Optional[int] = None
    original_filename: str
    stored_filename: str
    file_path: str
    file_size: int
    mime_type: str
    sha256_checksum: Optional[str] = None
    evidence_category: str
    source_stakeholder: str
    description: Optional[str] = None
    claimed_event_date: Optional[str] = None
    date_label: Optional[str] = None
    upload_timestamp: datetime
    processing_status: str
    manual_observations: Optional[str] = None
    tags: Optional[List[str]] = None
    review_status: Optional[str] = "PENDING_REVIEW"
    review_notes: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    extraction: Optional[ExtractionResultOut] = None


class EvidenceObservationUpdate(BaseModel):
    manual_observations: Optional[str] = None
    tags: Optional[List[str]] = None


class EvidenceReviewUpdate(BaseModel):
    decision: str = Field(..., pattern="^(APPROVED|EDITED|REJECTED)$")
    review_notes: Optional[str] = None
    reviewed_text: Optional[str] = None


# -------------------- Claim Schemas --------------------

class ClaimCreate(BaseModel):
    source_evidence_id: int
    investigation_id: Optional[int] = None
    claimant: str = Field(..., min_length=2, max_length=100)
    location: str = Field(..., min_length=2, max_length=200)
    condition_type: str = Field(..., min_length=2, max_length=120)
    polarity: str = Field(default="PRESENT", pattern="^(PRESENT|ABSENT|REPAIRED|UNKNOWN)$")
    description: str = Field(..., min_length=4)
    claimed_event_date: Optional[str] = None
    date_label: Optional[str] = None
    source_passage: Optional[str] = None


class ClaimReviewUpdate(BaseModel):
    decision: str = Field(..., pattern="^(APPROVED|EDITED|REJECTED)$")
    description: Optional[str] = None
    location: Optional[str] = None
    condition_type: Optional[str] = None
    polarity: Optional[str] = Field(None, pattern="^(PRESENT|ABSENT|REPAIRED|UNKNOWN)$")
    reviewer_notes: Optional[str] = None


class ClaimOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    claim_code: Optional[str] = None
    property_id: int
    investigation_id: Optional[int] = None
    source_evidence_id: int
    source_evidence_code: Optional[str] = None
    claimant: str
    location: str
    condition_type: str
    polarity: str
    description: str
    original_description: Optional[str] = None
    claimed_event_date: Optional[str] = None
    date_label: Optional[str] = None
    extraction_method: Optional[str] = "manual"
    source_passage: Optional[str] = None
    machine_confidence: Optional[str] = None
    human_review_status: Optional[str] = "PENDING_REVIEW"
    reviewer_notes: Optional[str] = None
    created_at: datetime


# -------------------- Analysis Output Schemas --------------------

class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_code: Optional[str] = None
    property_id: int
    title: str
    description: str
    location: str
    condition_type: str
    event_date: Optional[str] = None
    date_label: Optional[str] = None
    is_date_unknown: bool
    status: str
    uncertainty_level: str
    uncertainty_explanation: str
    uncertainty_factors: Optional[Dict[str, Any]] = None
    supporting_evidence_ids: Optional[List[int]] = None
    contradicting_evidence_ids: Optional[List[int]] = None
    related_claim_ids: Optional[List[int]] = None
    explanation: str
    human_review_status: str
    human_review_notes: Optional[str] = None
    created_at: datetime


class RelationshipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    property_id: int
    source_type: str
    source_id: int
    target_type: Optional[str] = None
    target_id: Optional[int] = None
    relationship_type: str
    explanation: str
    created_at: datetime


class ContradictionReviewUpdate(BaseModel):
    resolution_status: str = Field(..., pattern="^(OPEN|UNDER_REVIEW|RESOLVED|DISMISSED)$")
    reviewer_annotations: Optional[str] = None


class ContradictionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    contradiction_code: Optional[str] = None
    property_id: int
    category: str
    severity: str
    title: str
    explanation: str
    claim_ids: Optional[List[int]] = None
    evidence_ids: Optional[List[int]] = None
    location: Optional[str] = None
    condition_type: Optional[str] = None
    resolution_status: str
    detection_rule: Optional[str] = None
    reviewer_annotations: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class RecommendationUpdate(BaseModel):
    status: str = Field(..., pattern="^(OPEN|REQUESTED|OBTAINED|NOT_AVAILABLE)$")
    reviewer_notes: Optional[str] = None


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recommendation_code: Optional[str] = None
    property_id: int
    suggested_evidence_type: str
    related_claim_ids: Optional[List[int]] = None
    related_event_code: Optional[str] = None
    priority: str
    reason: str
    expected_relevance: str
    status: Optional[str] = "OPEN"
    reviewer_notes: Optional[str] = None
    created_at: datetime


class AnalysisRunResponse(BaseModel):
    property_id: int
    events_count: int
    contradictions_count: int
    relationships_count: int
    recommendations_count: int
    stage_summary: List[Dict[str, Any]]
    events: List[EventOut]
    contradictions: List[ContradictionOut]
    relationships: List[RelationshipOut]
    recommendations: List[RecommendationOut]


# -------------------- Review Audit & Graph Schemas --------------------

class ReviewRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    property_id: int
    entity_type: str
    entity_id: int
    reviewer_email: Optional[str] = None
    decision: str
    previous_value: Optional[Dict[str, Any]] = None
    new_value: Optional[Dict[str, Any]] = None
    notes: Optional[str] = None
    created_at: datetime


class GraphPayload(BaseModel):
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]


# -------------------- Report Schemas --------------------

class ReportCreate(BaseModel):
    title: Optional[str] = None


class ReportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_code: Optional[str] = None
    property_id: int
    title: str
    summary_text: str
    report_snapshot: Dict[str, Any]
    pdf_path: Optional[str] = None
    disclaimer: str
    generated_at: datetime


# -------------------- Inspection Schemas --------------------

class InspectionCreate(BaseModel):
    property_id: int
    investigation_id: Optional[int] = None
    inspector_id: int
    title: str = Field(..., min_length=3, max_length=255)
    instructions: Optional[str] = None
    inspection_date: Optional[str] = None
    checklist: Optional[List[Dict[str, Any]]] = None


class InspectionDraftUpdate(BaseModel):
    inspection_date: Optional[str] = None
    observations: Optional[str] = None
    checklist: Optional[List[Dict[str, Any]]] = None
    status: Optional[str] = Field(None, pattern="^(IN_PROGRESS|DRAFT)$")


class InspectionReviewAction(BaseModel):
    decision: str = Field(..., pattern="^(UNDER_REVIEW|REVISION_REQUIRED|ACCEPTED|COMPLETED)$")
    review_feedback: Optional[str] = None


class InspectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    inspection_code: Optional[str] = None
    property_id: int
    investigation_id: Optional[int] = None
    inspector_id: int
    inspector_email: Optional[str] = None
    inspector_name: Optional[str] = None
    property_name: Optional[str] = None
    title: str
    instructions: Optional[str] = None
    status: str
    inspection_date: Optional[str] = None
    checklist: Optional[List[Dict[str, Any]]] = None
    observations: Optional[str] = None
    review_feedback: Optional[str] = None
    submitted_at: Optional[datetime] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


# -------------------- Dashboard & Audit Schemas --------------------

class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    property_id: Optional[int] = None
    user_email: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[int] = None
    message: str
    details: Optional[Dict[str, Any]] = None
    created_at: datetime


class DashboardSummary(BaseModel):
    total_properties: int
    active_investigations: int
    total_evidence: int
    pending_evidence_reviews: int
    detected_contradictions: int
    contradictions_requiring_review: int
    unresolved_claims: int
    high_uncertainty_events: int
    recommendations_count: int
    event_status_breakdown: Dict[str, int]
    evidence_category_breakdown: Dict[str, int]
    recent_evidence: List[EvidenceOut]
    recent_activity: List[AuditLogOut]
