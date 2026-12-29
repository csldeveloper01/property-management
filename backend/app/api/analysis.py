from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    ConditionClaim,
    ConditionEvent,
    Contradiction,
    Evidence,
    EvidenceRelationship,
    Property,
    Recommendation,
    ReviewRecord,
    User,
)
from app.schemas import (
    AnalysisRunResponse,
    ClaimCreate,
    ClaimOut,
    ClaimReviewUpdate,
    ContradictionOut,
    ContradictionReviewUpdate,
    EventOut,
    RecommendationOut,
    RecommendationUpdate,
    RelationshipOut,
)
from app.security import assert_property_access, get_current_user, require_permission
from app.services.analysis_service import execute_property_analysis, log_audit

router = APIRouter(tags=["Claims & Analysis"])


def _get_property_or_404(db: Session, property_id: int) -> Property:
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    return prop


def _validate_investigation_belongs_to_property(db: Session, property_id: int, investigation_id: Optional[int]) -> None:
    if investigation_id is None:
        return
    from app.models import Investigation
    inv = (
        db.query(Investigation)
        .filter(Investigation.id == investigation_id, Investigation.property_id == property_id)
        .first()
    )
    if not inv:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Specified investigation does not belong to this property.",
        )


@router.get("/properties/{property_id}/claims", response_model=List[ClaimOut])
def list_claims(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    _get_property_or_404(db, property_id)
    _validate_investigation_belongs_to_property(db, property_id, investigation_id)
    q = db.query(ConditionClaim).filter(ConditionClaim.property_id == property_id)
    if investigation_id is not None:
        q = q.filter(ConditionClaim.investigation_id == investigation_id)
    claims = q.order_by(ConditionClaim.id.asc()).all()
    ev_codes = {
        e.id: (e.evidence_code or f"E{e.id:03d}")
        for e in db.query(Evidence).filter(Evidence.property_id == property_id).all()
    }
    output: List[ClaimOut] = []
    for c in claims:
        co = ClaimOut.model_validate(c)
        co.source_evidence_code = ev_codes.get(c.source_evidence_id)
        output.append(co)
    return output


@router.post("/properties/{property_id}/claims", response_model=ClaimOut, status_code=status.HTTP_201_CREATED)
def create_claim(
    property_id: int,
    payload: ClaimCreate,
    user: User = Depends(require_permission("claims:create")),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = _get_property_or_404(db, property_id)
    ev = (
        db.query(Evidence)
        .filter(Evidence.id == payload.source_evidence_id, Evidence.property_id == property_id)
        .first()
    )
    if not ev:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Source evidence record not found for this property.",
        )

    effective_inv_id = payload.investigation_id if payload.investigation_id is not None else ev.investigation_id
    _validate_investigation_belongs_to_property(db, property_id, effective_inv_id)
    if payload.investigation_id is not None and ev.investigation_id is not None and payload.investigation_id != ev.investigation_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cross-investigation association rejected: source evidence belongs to a different investigation.",
        )

    existing_count = db.query(ConditionClaim).filter(ConditionClaim.property_id == property_id).count()
    claim_code = f"CL{existing_count + 1:03d}"

    claim = ConditionClaim(
        claim_code=claim_code,
        property_id=property_id,
        investigation_id=effective_inv_id,
        source_evidence_id=ev.id,
        claimant=payload.claimant.strip(),
        location=payload.location.strip(),
        condition_type=payload.condition_type.strip(),
        polarity=payload.polarity,
        description=payload.description.strip(),
        original_description=payload.description.strip(),
        claimed_event_date=payload.claimed_event_date.strip()
        if payload.claimed_event_date and payload.claimed_event_date.strip()
        else None,
        date_label=payload.date_label.strip() if payload.date_label and payload.date_label.strip() else None,
        source_passage=payload.source_passage.strip() if payload.source_passage else None,
        extraction_method="manual",
        human_review_status="PENDING_REVIEW",
    )
    db.add(claim)
    db.flush()
    log_audit(
        db,
        action="CLAIM_CREATED",
        entity_type="claim",
        property_id=property_id,
        entity_id=claim.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Created claim {claim_code} from {ev.evidence_code} for '{prop.name}'.",
    )
    db.commit()
    db.refresh(claim)

    co = ClaimOut.model_validate(claim)
    co.source_evidence_code = ev.evidence_code
    return co


@router.put("/claims/{claim_id}/review", response_model=ClaimOut)
def review_claim(
    claim_id: int,
    payload: ClaimReviewUpdate,
    user: User = Depends(require_permission("claims:review")),
    db: Session = Depends(get_db),
):
    claim = db.query(ConditionClaim).filter(ConditionClaim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Claim not found.")
    assert_property_access(db, user, claim.property_id)

    prev = {
        "description": claim.description,
        "location": claim.location,
        "condition_type": claim.condition_type,
        "polarity": claim.polarity,
        "human_review_status": claim.human_review_status,
    }
    if not claim.original_description:
        claim.original_description = claim.description

    if payload.description is not None:
        claim.description = payload.description.strip()
    if payload.location is not None:
        claim.location = payload.location.strip()
    if payload.condition_type is not None:
        claim.condition_type = payload.condition_type.strip()
    if payload.polarity is not None:
        claim.polarity = payload.polarity
    claim.human_review_status = payload.decision
    claim.reviewer_notes = payload.reviewer_notes

    db.add(
        ReviewRecord(
            property_id=claim.property_id,
            entity_type="claim",
            entity_id=claim.id,
            reviewer_id=user.id,
            reviewer_email=user.email,
            decision=payload.decision,
            previous_value=prev,
            new_value={
                "description": claim.description,
                "location": claim.location,
                "condition_type": claim.condition_type,
                "polarity": claim.polarity,
                "human_review_status": claim.human_review_status,
            },
            notes=payload.reviewer_notes,
        )
    )
    log_audit(
        db,
        action="CLAIM_REVIEWED",
        entity_type="claim",
        property_id=claim.property_id,
        entity_id=claim.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Reviewer marked claim {claim.claim_code} as {payload.decision}.",
    )
    db.commit()
    db.refresh(claim)
    ev = db.query(Evidence).filter(Evidence.id == claim.source_evidence_id).first()
    co = ClaimOut.model_validate(claim)
    co.source_evidence_code = ev.evidence_code if ev else None
    return co


@router.post("/properties/{property_id}/analyze", response_model=AnalysisRunResponse)
def analyze_property(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(require_permission("investigations:analyze")),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = _get_property_or_404(db, property_id)
    _validate_investigation_belongs_to_property(db, property_id, investigation_id)
    return execute_property_analysis(db, prop, investigation_id=investigation_id, user_id=user.id, user_email=user.email)


@router.get("/properties/{property_id}/contradictions", response_model=List[ContradictionOut])
def get_contradictions(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    _get_property_or_404(db, property_id)
    _validate_investigation_belongs_to_property(db, property_id, investigation_id)
    q = db.query(Contradiction).filter(Contradiction.property_id == property_id)
    if investigation_id is not None:
        q = q.filter(Contradiction.investigation_id == investigation_id)
    return q.order_by(Contradiction.id.asc()).all()


@router.put("/contradictions/{contradiction_id}/review", response_model=ContradictionOut)
def review_contradiction(
    contradiction_id: int,
    payload: ContradictionReviewUpdate,
    user: User = Depends(require_permission("contradictions:review")),
    db: Session = Depends(get_db),
):
    ct = db.query(Contradiction).filter(Contradiction.id == contradiction_id).first()
    if not ct:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Contradiction not found.")
    assert_property_access(db, user, ct.property_id)

    prev = {"resolution_status": ct.resolution_status, "annotations": ct.reviewer_annotations}
    ct.resolution_status = payload.resolution_status
    ct.reviewer_annotations = payload.reviewer_annotations
    ct.reviewed_by_id = user.id
    ct.reviewed_at = datetime.now(timezone.utc)

    db.add(
        ReviewRecord(
            property_id=ct.property_id,
            entity_type="contradiction",
            entity_id=ct.id,
            reviewer_id=user.id,
            reviewer_email=user.email,
            decision="ANNOTATED",
            previous_value=prev,
            new_value={"resolution_status": ct.resolution_status, "annotations": ct.reviewer_annotations},
            notes=payload.reviewer_annotations,
        )
    )
    log_audit(
        db,
        action="CONTRADICTION_REVIEWED",
        entity_type="contradiction",
        property_id=ct.property_id,
        entity_id=ct.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Updated contradiction {ct.contradiction_code} status to {ct.resolution_status}.",
    )
    db.commit()
    db.refresh(ct)
    return ct


@router.get("/properties/{property_id}/timeline", response_model=List[EventOut])
def get_timeline(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    _get_property_or_404(db, property_id)
    _validate_investigation_belongs_to_property(db, property_id, investigation_id)
    q = db.query(ConditionEvent).filter(ConditionEvent.property_id == property_id)
    if investigation_id is not None:
        q = q.filter(ConditionEvent.investigation_id == investigation_id)
    return q.order_by(ConditionEvent.is_date_unknown.asc(), ConditionEvent.event_date.asc(), ConditionEvent.id.asc()).all()


@router.get("/properties/{property_id}/relationships", response_model=List[RelationshipOut])
def get_relationships(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    _get_property_or_404(db, property_id)
    _validate_investigation_belongs_to_property(db, property_id, investigation_id)
    q = db.query(EvidenceRelationship).filter(EvidenceRelationship.property_id == property_id)
    if investigation_id is not None:
        q = q.filter(EvidenceRelationship.investigation_id == investigation_id)
    return q.order_by(EvidenceRelationship.id.asc()).all()


@router.get("/properties/{property_id}/recommendations", response_model=List[RecommendationOut])
def get_recommendations(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    _get_property_or_404(db, property_id)
    _validate_investigation_belongs_to_property(db, property_id, investigation_id)
    q = db.query(Recommendation).filter(Recommendation.property_id == property_id)
    if investigation_id is not None:
        q = q.filter(Recommendation.investigation_id == investigation_id)
    return q.order_by(Recommendation.id.asc()).all()


@router.put("/recommendations/{rec_id}", response_model=RecommendationOut)
def update_recommendation_status(
    rec_id: int,
    payload: RecommendationUpdate,
    user: User = Depends(require_permission("recommendations:update")),
    db: Session = Depends(get_db),
):
    rec = db.query(Recommendation).filter(Recommendation.id == rec_id).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation not found.")
    assert_property_access(db, user, rec.property_id)

    rec.status = payload.status
    if payload.reviewer_notes is not None:
        rec.reviewer_notes = payload.reviewer_notes
    log_audit(
        db,
        action="RECOMMENDATION_UPDATED",
        entity_type="recommendation",
        property_id=rec.property_id,
        entity_id=rec.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Updated recommendation {rec.recommendation_code} to {rec.status}.",
    )
    db.commit()
    db.refresh(rec)
    return rec
