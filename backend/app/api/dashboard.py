from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    AuditLog,
    ConditionEvent,
    Contradiction,
    Evidence,
    Property,
    Recommendation,
    User,
)
from app.schemas import AuditLogOut, DashboardSummary
from app.security import get_accessible_property_ids, get_current_user

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def get_dashboard_summary(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible = get_accessible_property_ids(db, user)

    def _scope(query, model_prop_col):
        if accessible is None:
            return query
        if not accessible:
            return query.filter(False)
        return query.filter(model_prop_col.in_(accessible))

    prop_q = _scope(db.query(Property), Property.id)
    ev_q = _scope(db.query(Evidence), Evidence.property_id)
    contra_q = _scope(db.query(Contradiction), Contradiction.property_id)
    event_q = _scope(db.query(ConditionEvent), ConditionEvent.property_id)
    rec_q = _scope(db.query(Recommendation), Recommendation.property_id)
    audit_q = _scope(db.query(AuditLog), AuditLog.property_id) if accessible is not None else db.query(AuditLog)

    total_properties = prop_q.count()
    active_investigations = prop_q.filter(Property.status == "ACTIVE").count()
    total_evidence = ev_q.count()
    pending_evidence_reviews = ev_q.filter(Evidence.review_status == "PENDING_REVIEW").count()
    detected_contradictions = contra_q.count()
    contradictions_requiring_review = contra_q.filter(
        Contradiction.resolution_status.in_(["OPEN", "UNDER_REVIEW"])
    ).count()
    unresolved_claims = event_q.filter(
        ConditionEvent.status.in_(["CONTRADICTED", "UNVERIFIED", "PARTIALLY_SUPPORTED"])
    ).count()
    high_uncertainty_events = event_q.filter(ConditionEvent.uncertainty_level == "HIGH").count()
    recommendations_count = rec_q.count()

    event_rows = (
        _scope(db.query(ConditionEvent.status, func.count(ConditionEvent.id)), ConditionEvent.property_id)
        .group_by(ConditionEvent.status)
        .all()
    )
    event_status_breakdown = {row[0]: row[1] for row in event_rows}

    cat_rows = (
        _scope(db.query(Evidence.evidence_category, func.count(Evidence.id)), Evidence.property_id)
        .group_by(Evidence.evidence_category)
        .all()
    )
    evidence_category_breakdown = {row[0]: row[1] for row in cat_rows}

    recent_evidence = ev_q.order_by(Evidence.upload_timestamp.desc()).limit(6).all()
    recent_activity = audit_q.order_by(AuditLog.created_at.desc()).limit(10).all()

    return DashboardSummary(
        total_properties=total_properties,
        active_investigations=active_investigations,
        total_evidence=total_evidence,
        pending_evidence_reviews=pending_evidence_reviews,
        detected_contradictions=detected_contradictions,
        contradictions_requiring_review=contradictions_requiring_review,
        unresolved_claims=unresolved_claims,
        high_uncertainty_events=high_uncertainty_events,
        recommendations_count=recommendations_count,
        event_status_breakdown=event_status_breakdown,
        evidence_category_breakdown=evidence_category_breakdown,
        recent_evidence=recent_evidence,
        recent_activity=recent_activity,
    )


@router.get("/audit-logs", response_model=List[AuditLogOut])
def list_audit_logs(
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible = get_accessible_property_ids(db, user)
    q = db.query(AuditLog)
    if accessible is not None:
        if not accessible:
            return []
        q = q.filter(AuditLog.property_id.in_(accessible))
    return q.order_by(AuditLog.created_at.desc()).limit(limit).all()
