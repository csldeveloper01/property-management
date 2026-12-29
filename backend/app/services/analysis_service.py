from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    ConditionClaim,
    ConditionEvent,
    Contradiction,
    Evidence,
    EvidenceRelationship,
    Property,
    Recommendation,
)
from app.services.dapcr import ClaimRecord, EvidenceRecord, run_dapcr_analysis


def log_audit(
    db: Session,
    action: str,
    entity_type: str,
    message: str,
    property_id: int | None = None,
    investigation_id: int | None = None,
    entity_id: int | None = None,
    user_id: int | None = None,
    user_email: str | None = None,
    details: Dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        property_id=property_id,
        investigation_id=investigation_id,
        user_id=user_id,
        user_email=user_email,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        message=message,
        details=details,
    )
    db.add(entry)
    return entry


def execute_property_analysis(
    db: Session,
    prop: Property,
    investigation_id: int | None = None,
    user_id: int | None = None,
    user_email: str | None = None,
) -> Dict[str, Any]:
    """
    Load real evidence & claim records for a property (or strictly a single investigation)
    from the database, execute the pure DAPCR engine, and persist updated analysis records
    atomically within a single transaction.
    """
    ev_q = db.query(Evidence).filter(Evidence.property_id == prop.id)
    cl_q = db.query(ConditionClaim).filter(ConditionClaim.property_id == prop.id)
    if investigation_id is not None:
        ev_q = ev_q.filter(Evidence.investigation_id == investigation_id)
        cl_q = cl_q.filter(ConditionClaim.investigation_id == investigation_id)

    evidence_rows: List[Evidence] = ev_q.order_by(Evidence.id.asc()).all()
    claim_rows: List[ConditionClaim] = cl_q.order_by(ConditionClaim.id.asc()).all()

    ev_inputs: List[EvidenceRecord] = []
    for ev in evidence_rows:
        extracted_text = ""
        if ev.extraction:
            extracted_text = ev.extraction.reviewed_text or ev.extraction.raw_text or ""
        ev_inputs.append(
            EvidenceRecord(
                id=ev.id,
                evidence_code=ev.evidence_code or f"E{ev.id:03d}",
                original_filename=ev.original_filename,
                evidence_category=ev.evidence_category,
                source_stakeholder=ev.source_stakeholder,
                description=ev.description or "",
                claimed_event_date=ev.claimed_event_date,
                date_label=ev.date_label,
                processing_status=ev.processing_status,
                extracted_text=extracted_text,
                manual_observations=ev.manual_observations or "",
                tags=ev.tags or [],
            )
        )

    claim_inputs: List[ClaimRecord] = []
    for c in claim_rows:
        # Exclude claims explicitly rejected by a human reviewer
        if c.human_review_status == "REJECTED":
            continue
        claim_inputs.append(
            ClaimRecord(
                id=c.id,
                claim_code=c.claim_code or f"CL{c.id:03d}",
                source_evidence_id=c.source_evidence_id,
                claimant=c.claimant,
                location=c.location,
                condition_type=c.condition_type,
                polarity=c.polarity,
                description=c.description,
                claimed_event_date=c.claimed_event_date,
                date_label=c.date_label,
            )
        )

    result = run_dapcr_analysis(ev_inputs, claim_inputs)

    # Scoped delete inside transaction so other investigations are NEVER affected
    ev_del = db.query(ConditionEvent).filter(ConditionEvent.property_id == prop.id)
    rel_del = db.query(EvidenceRelationship).filter(EvidenceRelationship.property_id == prop.id)
    ct_del = db.query(Contradiction).filter(Contradiction.property_id == prop.id)
    rec_del = db.query(Recommendation).filter(Recommendation.property_id == prop.id)
    if investigation_id is not None:
        ev_del = ev_del.filter(ConditionEvent.investigation_id == investigation_id)
        rel_del = rel_del.filter(EvidenceRelationship.investigation_id == investigation_id)
        ct_del = ct_del.filter(Contradiction.investigation_id == investigation_id)
        rec_del = rec_del.filter(Recommendation.investigation_id == investigation_id)
    else:
        # Property-level legacy run only replaces unassigned (investigation_id IS NULL) rows
        ev_del = ev_del.filter(ConditionEvent.investigation_id.is_(None))
        rel_del = rel_del.filter(EvidenceRelationship.investigation_id.is_(None))
        ct_del = ct_del.filter(Contradiction.investigation_id.is_(None))
        rec_del = rec_del.filter(Recommendation.investigation_id.is_(None))

    try:
        ev_del.delete(synchronize_session=False)
        rel_del.delete(synchronize_session=False)
        ct_del.delete(synchronize_session=False)
        rec_del.delete(synchronize_session=False)
        db.flush()

        created_events: List[ConditionEvent] = []
        for e in result["events"]:
            row = ConditionEvent(
                event_code=e["event_code"],
                property_id=prop.id,
                investigation_id=investigation_id,
                title=e["title"],
                description=e["description"],
                location=e["location"],
                condition_type=e["condition_type"],
                event_date=e["event_date"],
                date_label=e["date_label"],
                is_date_unknown=e["is_date_unknown"],
                status=e["status"],
                uncertainty_level=e["uncertainty_level"],
                uncertainty_explanation=e["uncertainty_explanation"],
                uncertainty_factors=e["uncertainty_factors"],
                supporting_evidence_ids=e["supporting_evidence_ids"],
                contradicting_evidence_ids=e["contradicting_evidence_ids"],
                related_claim_ids=e["related_claim_ids"],
                explanation=e["explanation"],
                human_review_status="PENDING_REVIEW",
            )
            db.add(row)
            created_events.append(row)

        created_rels: List[EvidenceRelationship] = []
        for r in result["relationships"]:
            row = EvidenceRelationship(
                property_id=prop.id,
                investigation_id=investigation_id,
                source_type=r["source_type"],
                source_id=r["source_id"],
                target_type=r["target_type"],
                target_id=r["target_id"],
                relationship_type=r["relationship_type"],
                explanation=r["explanation"],
            )
            db.add(row)
            created_rels.append(row)

        created_contras: List[Contradiction] = []
        for ct in result["contradictions"]:
            row = Contradiction(
                contradiction_code=ct["contradiction_code"],
                property_id=prop.id,
                investigation_id=investigation_id,
                category=ct["category"],
                severity=ct["severity"],
                title=ct["title"],
                explanation=ct["explanation"],
                claim_ids=ct["claim_ids"],
                evidence_ids=ct["evidence_ids"],
                location=ct["location"],
                condition_type=ct["condition_type"],
                resolution_status=ct["resolution_status"],
                detection_rule=f"dapcr_rule:{ct['category'].lower()}",
            )
            db.add(row)
            created_contras.append(row)

        created_recs: List[Recommendation] = []
        for rc in result["recommendations"]:
            row = Recommendation(
                recommendation_code=rc["recommendation_code"],
                property_id=prop.id,
                investigation_id=investigation_id,
                suggested_evidence_type=rc["suggested_evidence_type"],
                related_claim_ids=rc["related_claim_ids"],
                related_event_code=rc["related_event_code"],
                priority=rc["priority"],
                reason=rc["reason"],
                expected_relevance=rc["expected_relevance"],
                status="OPEN",
            )
            db.add(row)
            created_recs.append(row)

        scope_label = f"investigation #{investigation_id}" if investigation_id is not None else f"property '{prop.name}'"
        log_audit(
            db,
            action="DAPCR_ANALYSIS_COMPLETED",
            entity_type="investigation" if investigation_id is not None else "property",
            property_id=prop.id,
            investigation_id=investigation_id,
            entity_id=investigation_id if investigation_id is not None else prop.id,
            user_id=user_id,
            user_email=user_email,
            message=(
                f"DAPCR analysis completed for {scope_label}: "
                f"{len(created_events)} event(s), {len(created_contras)} contradiction(s), "
                f"{len(created_rels)} relationship(s), {len(created_recs)} recommendation(s)."
            ),
            details={
                "evidence_count": len(evidence_rows),
                "claim_count": len(claim_rows),
                "stages": len(result["stage_summary"]),
            },
        )

        db.commit()
    except Exception:
        db.rollback()
        raise

    for r in created_events:
        db.refresh(r)
    for r in created_rels:
        db.refresh(r)
    for r in created_contras:
        db.refresh(r)
    for r in created_recs:
        db.refresh(r)

    return {
        "property_id": prop.id,
        "events_count": len(created_events),
        "contradictions_count": len(created_contras),
        "relationships_count": len(created_rels),
        "recommendations_count": len(created_recs),
        "stage_summary": result["stage_summary"],
        "events": created_events,
        "contradictions": created_contras,
        "relationships": created_rels,
        "recommendations": created_recs,
    }
