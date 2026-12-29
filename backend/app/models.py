from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    Index,
    Boolean,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False, default="TENANT", index=True)
    # ADMINISTRATOR, PROPERTY_OWNER, TENANT, INSPECTOR, REVIEWER
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    assignments = relationship("PropertyAssignment", back_populates="user", cascade="all, delete-orphan")


class PropertyAssignment(Base):
    __tablename__ = "property_assignments"

    id = Column(Integer, primary_key=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assignment_role = Column(String(50), nullable=False, default="VIEWER")
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    user = relationship("User", back_populates="assignments")
    property = relationship("Property", back_populates="assignments")

    __table_args__ = (
        UniqueConstraint("property_id", "user_id", name="uq_property_user_assignment"),
    )


class Property(Base):
    __tablename__ = "properties"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, index=True)
    address = Column(String(500), nullable=False)
    property_type = Column(String(100), nullable=False, default="Apartment")
    description = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="ACTIVE", index=True)  # ACTIVE, ARCHIVED
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    assignments = relationship("PropertyAssignment", back_populates="property", cascade="all, delete-orphan")
    investigations = relationship("Investigation", back_populates="property", cascade="all, delete-orphan")
    evidence_items = relationship("Evidence", back_populates="property", cascade="all, delete-orphan")
    claims = relationship("ConditionClaim", back_populates="property", cascade="all, delete-orphan")
    events = relationship("ConditionEvent", back_populates="property", cascade="all, delete-orphan")
    relationships = relationship("EvidenceRelationship", back_populates="property", cascade="all, delete-orphan")
    contradictions = relationship("Contradiction", back_populates="property", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="property", cascade="all, delete-orphan")
    reports = relationship("DisputeReport", back_populates="property", cascade="all, delete-orphan")


class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(Integer, primary_key=True, index=True)
    investigation_code = Column(String(32), nullable=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(50), nullable=False, default="OPEN", index=True)  # OPEN, IN_REVIEW, RESOLVED, ARCHIVED
    lead_reviewer_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    property = relationship("Property", back_populates="investigations")


class Evidence(Base):
    __tablename__ = "evidence"

    id = Column(Integer, primary_key=True, index=True)
    evidence_code = Column(String(32), nullable=True, index=True)  # e.g. E001
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    uploaded_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), nullable=False, unique=True)
    file_path = Column(String(1000), nullable=False)
    file_size = Column(Integer, nullable=False, default=0)
    mime_type = Column(String(100), nullable=False)
    sha256_checksum = Column(String(64), nullable=True, index=True)
    evidence_category = Column(String(100), nullable=False, index=True)
    source_stakeholder = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    # Claimed event date MUST remain null/unknown if not provided — never substituted with upload_timestamp
    claimed_event_date = Column(String(50), nullable=True)  # ISO date YYYY-MM-DD or null
    date_label = Column(String(100), nullable=True)
    upload_timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    processing_status = Column(String(50), nullable=False, default="UPLOADED", index=True)
    # UPLOADED, EXTRACTED, PARTIAL, MANUAL_REVIEW_REQUIRED, FAILED
    manual_observations = Column(Text, nullable=True)
    tags = Column(JSON, nullable=True, default=list)

    # Human Review Tracking
    review_status = Column(String(50), nullable=False, default="PENDING_REVIEW", index=True)
    # PENDING_REVIEW, APPROVED, EDITED, REJECTED
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_notes = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)

    property = relationship("Property", back_populates="evidence_items")
    extraction = relationship(
        "ExtractionResult", back_populates="evidence", uselist=False, cascade="all, delete-orphan"
    )
    claims = relationship("ConditionClaim", back_populates="source_evidence", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_evidence_property_category", "property_id", "evidence_category"),
    )


class ExtractionResult(Base):
    __tablename__ = "extraction_results"

    id = Column(Integer, primary_key=True, index=True)
    evidence_id = Column(
        Integer, ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    extraction_method = Column(String(100), nullable=False)
    # pymupdf_text, pymupdf_ocr_fallback, image_metadata_manual, llm_assisted, unsupported
    status = Column(String(50), nullable=False)  # SUCCESS, PARTIAL, MANUAL_ONLY, FAILED
    raw_text = Column(Text, nullable=True)
    reviewed_text = Column(Text, nullable=True)  # Separate human-edited text; raw_text stays preserved!
    candidate_dates = Column(JSON, nullable=True, default=list)
    damage_mentions = Column(JSON, nullable=True, default=list)
    image_metadata = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    is_user_provided = Column(Boolean, default=False, nullable=False)
    extracted_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # v2 AI / OCR / CV metadata
    provider_name = Column(String(120), nullable=True)
    model_name = Column(String(120), nullable=True)
    document_summary = Column(Text, nullable=True)
    structured_payload = Column(JSON, nullable=True)
    ocr_used = Column(Boolean, default=False, nullable=False)
    ocr_limitations = Column(Text, nullable=True)
    cv_status = Column(String(80), nullable=True, default="UNAVAILABLE")
    machine_confidence_note = Column(Text, nullable=True)
    human_review_status = Column(String(50), nullable=False, default="PENDING_REVIEW")

    evidence = relationship("Evidence", back_populates="extraction")


class ConditionClaim(Base):
    __tablename__ = "condition_claims"

    id = Column(Integer, primary_key=True, index=True)
    claim_code = Column(String(32), nullable=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    source_evidence_id = Column(Integer, ForeignKey("evidence.id", ondelete="CASCADE"), nullable=False, index=True)
    claimant = Column(String(100), nullable=False)
    location = Column(String(200), nullable=False, index=True)
    condition_type = Column(String(120), nullable=False, index=True)
    polarity = Column(String(50), nullable=False, default="PRESENT")
    # PRESENT, ABSENT, REPAIRED, UNKNOWN
    description = Column(Text, nullable=False)
    original_description = Column(Text, nullable=True)  # Preserves original machine/initial text on edit
    claimed_event_date = Column(String(50), nullable=True)
    date_label = Column(String(100), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    # Provenance & Human Review
    extraction_method = Column(String(100), nullable=True, default="manual")
    source_passage = Column(Text, nullable=True)
    machine_confidence = Column(String(50), nullable=True)
    human_review_status = Column(String(50), nullable=False, default="PENDING_REVIEW")
    reviewer_notes = Column(Text, nullable=True)

    property = relationship("Property", back_populates="claims")
    source_evidence = relationship("Evidence", back_populates="claims")


class ConditionEvent(Base):
    __tablename__ = "condition_events"

    id = Column(Integer, primary_key=True, index=True)
    event_code = Column(String(32), nullable=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=False)
    location = Column(String(200), nullable=False)
    condition_type = Column(String(120), nullable=False)
    event_date = Column(String(50), nullable=True)
    date_label = Column(String(100), nullable=True)
    is_date_unknown = Column(Boolean, default=False, nullable=False, index=True)
    status = Column(String(50), nullable=False, index=True)
    # SUPPORTED, PARTIALLY_SUPPORTED, CONTRADICTED, UNVERIFIED
    uncertainty_level = Column(String(20), nullable=False, index=True)
    uncertainty_explanation = Column(Text, nullable=False)
    uncertainty_factors = Column(JSON, nullable=True, default=dict)
    supporting_evidence_ids = Column(JSON, nullable=True, default=list)
    contradicting_evidence_ids = Column(JSON, nullable=True, default=list)
    related_claim_ids = Column(JSON, nullable=True, default=list)
    explanation = Column(Text, nullable=False)
    human_review_status = Column(String(50), nullable=False, default="PENDING_REVIEW")
    human_review_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    property = relationship("Property", back_populates="events")


class EvidenceRelationship(Base):
    __tablename__ = "evidence_relationships"

    id = Column(Integer, primary_key=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    source_type = Column(String(50), nullable=False)  # evidence, claim
    source_id = Column(Integer, nullable=False)
    target_type = Column(String(50), nullable=True)  # evidence, claim, event
    target_id = Column(Integer, nullable=True)
    relationship_type = Column(String(50), nullable=False, index=True)
    # SUPPORTS, CONTRADICTS, RELATES_TO, REFERS_TO, LOCATED_AT, INSUFFICIENT, DOCUMENTS_REPAIR
    explanation = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    property = relationship("Property", back_populates="relationships")


class Contradiction(Base):
    __tablename__ = "contradictions"

    id = Column(Integer, primary_key=True, index=True)
    contradiction_code = Column(String(32), nullable=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    category = Column(String(80), nullable=False, index=True)
    severity = Column(String(20), nullable=False, index=True)
    title = Column(String(255), nullable=False)
    explanation = Column(Text, nullable=False)
    claim_ids = Column(JSON, nullable=True, default=list)
    evidence_ids = Column(JSON, nullable=True, default=list)
    location = Column(String(200), nullable=True)
    condition_type = Column(String(120), nullable=True)
    resolution_status = Column(String(50), nullable=False, default="OPEN", index=True)
    # OPEN, UNDER_REVIEW, RESOLVED, DISMISSED
    detection_rule = Column(String(120), nullable=True)
    reviewer_annotations = Column(Text, nullable=True)
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    property = relationship("Property", back_populates="contradictions")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    recommendation_code = Column(String(32), nullable=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    suggested_evidence_type = Column(String(150), nullable=False)
    related_claim_ids = Column(JSON, nullable=True, default=list)
    related_event_code = Column(String(32), nullable=True)
    priority = Column(String(20), nullable=False, index=True)
    reason = Column(Text, nullable=False)
    expected_relevance = Column(Text, nullable=False)
    status = Column(String(40), nullable=False, default="OPEN")  # OPEN, REQUESTED, OBTAINED, NOT_AVAILABLE
    reviewer_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    property = relationship("Property", back_populates="recommendations")


class DisputeReport(Base):
    __tablename__ = "dispute_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_code = Column(String(32), nullable=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    summary_text = Column(Text, nullable=False)
    report_snapshot = Column(JSON, nullable=False)
    pdf_path = Column(String(1000), nullable=True)
    disclaimer = Column(Text, nullable=False)
    generated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    property = relationship("Property", back_populates="reports")


class ReviewRecord(Base):
    """Immutable audit record of human review actions on extractions, claims, and contradictions."""
    __tablename__ = "review_records"

    id = Column(Integer, primary_key=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    entity_type = Column(String(50), nullable=False, index=True)  # evidence, extraction, claim, contradiction
    entity_id = Column(Integer, nullable=False, index=True)
    reviewer_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_email = Column(String(255), nullable=True)
    decision = Column(String(50), nullable=False)  # APPROVED, EDITED, REJECTED, ANNOTATED
    previous_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class Inspection(Base):
    """Persistent field inspection record with explicit, backend-enforced workflow states."""
    __tablename__ = "inspections"

    id = Column(Integer, primary_key=True, index=True)
    inspection_code = Column(String(32), nullable=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    inspector_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(255), nullable=False)
    instructions = Column(Text, nullable=True)
    status = Column(String(40), nullable=False, default="ASSIGNED", index=True)
    # ASSIGNED, IN_PROGRESS, DRAFT, SUBMITTED, UNDER_REVIEW, REVISION_REQUIRED, ACCEPTED, COMPLETED
    inspection_date = Column(String(50), nullable=True)
    checklist = Column(JSON, nullable=True, default=list)  # [{item, checked, note}]
    observations = Column(Text, nullable=True)
    review_feedback = Column(Text, nullable=True)
    reviewed_by_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    property_id = Column(Integer, ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True)
    investigation_id = Column(Integer, ForeignKey("investigations.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    user_email = Column(String(255), nullable=True)
    action = Column(String(100), nullable=False, index=True)
    entity_type = Column(String(80), nullable=False)
    entity_id = Column(Integer, nullable=True)
    message = Column(Text, nullable=False)
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
