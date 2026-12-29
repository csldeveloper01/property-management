from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    ConditionClaim,
    ConditionEvent,
    Evidence,
    EvidenceRelationship,
    Investigation,
    Property,
    ReviewRecord,
    User,
)
from app.schemas import GraphPayload, InvestigationCreate, InvestigationOut, ReviewRecordOut
from app.security import (
    assert_property_access,
    get_accessible_property_ids,
    get_current_user,
    require_permission,
)
from app.services.analysis_service import log_audit

router = APIRouter(tags=["Investigations, Graph & Reviews"])


@router.get("/investigations", response_model=List[InvestigationOut])
def list_accessible_investigations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible = get_accessible_property_ids(db, user)
    q = db.query(Investigation)
    if accessible is not None:
        if not accessible:
            return []
        q = q.filter(Investigation.property_id.in_(accessible))
    return q.order_by(Investigation.updated_at.desc()).all()


@router.get("/properties/{property_id}/investigations", response_model=List[InvestigationOut])
def list_property_investigations(
    property_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    return (
        db.query(Investigation)
        .filter(Investigation.property_id == property_id)
        .order_by(Investigation.created_at.desc())
        .all()
    )


@router.post(
    "/properties/{property_id}/investigations",
    response_model=InvestigationOut,
    status_code=status.HTTP_201_CREATED,
)
def create_investigation(
    property_id: int,
    payload: InvestigationCreate,
    user: User = Depends(require_permission("investigations:create")),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    count = db.query(Investigation).filter(Investigation.property_id == property_id).count()
    inv = Investigation(
        investigation_code=f"INV-{property_id:02d}-{count + 1:02d}",
        property_id=property_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        status="OPEN",
        lead_reviewer_id=user.id,
    )
    db.add(inv)
    db.flush()
    log_audit(
        db,
        action="INVESTIGATION_CREATED",
        entity_type="investigation",
        property_id=property_id,
        entity_id=inv.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Created investigation {inv.investigation_code}: '{inv.title}'.",
    )
    db.commit()
    db.refresh(inv)
    return inv


@router.get("/properties/{property_id}/graph", response_model=GraphPayload)
def get_relationship_graph(
    property_id: int,
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Build a grounded, non-arbitrary relationship graph from actual DB records:
    Evidence, Claims, Condition Events, Locations, Stakeholders, and Maintenance items.
    Optionally scoped strictly to a single investigation_id.
    """
    assert_property_access(db, user, property_id)

    ev_q = db.query(Evidence).filter(Evidence.property_id == property_id)
    cl_q = db.query(ConditionClaim).filter(ConditionClaim.property_id == property_id)
    evt_q = db.query(ConditionEvent).filter(ConditionEvent.property_id == property_id)
    rel_q = db.query(EvidenceRelationship).filter(EvidenceRelationship.property_id == property_id)

    if investigation_id is not None:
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
        ev_q = ev_q.filter(Evidence.investigation_id == investigation_id)
        cl_q = cl_q.filter(ConditionClaim.investigation_id == investigation_id)
        evt_q = evt_q.filter(ConditionEvent.investigation_id == investigation_id)
        rel_q = rel_q.filter(EvidenceRelationship.investigation_id == investigation_id)

    evidence_rows = ev_q.all()
    claim_rows = cl_q.all()
    event_rows = evt_q.all()
    rel_rows = rel_q.all()

    nodes = []
    edges = []
    seen_nodes = set()

    def add_node(node_id: str, label: str, node_type: str, subtitle: str = "", meta: dict | None = None):
        if node_id in seen_nodes:
            return
        seen_nodes.add(node_id)
        nodes.append({
            "id": node_id,
            "label": label,
            "type": node_type,
            "subtitle": subtitle,
            "meta": meta or {},
        })

    # Evidence + Stakeholder nodes
    for ev in evidence_rows:
        code = ev.evidence_code or f"E{ev.id:03d}"
        is_maint = ev.evidence_category.lower() in ("repair invoice", "maintenance record")
        ev_node_id = f"evidence:{ev.id}"
        add_node(
            ev_node_id,
            code,
            "maintenance" if is_maint else "evidence",
            ev.original_filename,
            {
                "id": ev.id,
                "category": ev.evidence_category,
                "stakeholder": ev.source_stakeholder,
                "date": ev.date_label or ev.claimed_event_date or "Unknown date",
                "processing_status": ev.processing_status,
                "review_status": ev.review_status,
                "description": ev.description,
            },
        )
        sh_id = f"stakeholder:{ev.source_stakeholder.lower().replace(' ', '_')}"
        add_node(sh_id, ev.source_stakeholder, "stakeholder", "Stakeholder")
        edges.append({
            "source": sh_id,
            "target": ev_node_id,
            "type": "REFERS_TO",
            "explanation": f"{ev.source_stakeholder} submitted evidence {code}.",
        })

    # Claim + Location nodes
    for c in claim_rows:
        code = c.claim_code or f"CL{c.id:03d}"
        c_node_id = f"claim:{c.id}"
        add_node(
            c_node_id,
            code,
            "claim",
            f"{c.condition_type} ({c.polarity})",
            {
                "id": c.id,
                "claimant": c.claimant,
                "location": c.location,
                "condition_type": c.condition_type,
                "polarity": c.polarity,
                "description": c.description,
                "date": c.date_label or c.claimed_event_date or "Unknown date",
                "review_status": c.human_review_status,
            },
        )
        loc_id = f"location:{c.location.lower().replace(' ', '_')}"
        add_node(loc_id, c.location, "location", "Property location")
        edges.append({
            "source": c_node_id,
            "target": loc_id,
            "type": "LOCATED_AT",
            "explanation": f"Claim {code} refers to location '{c.location}'.",
        })

    # Event nodes (linked to related claims)
    for ev_row in event_rows:
        code = ev_row.event_code or f"EV{ev_row.id:03d}"
        evt_node_id = f"event:{ev_row.id}"
        add_node(
            evt_node_id,
            code,
            "event",
            f"{ev_row.status} · {ev_row.date_label or ev_row.event_date or 'Unknown'}",
            {
                "id": ev_row.id,
                "title": ev_row.title,
                "status": ev_row.status,
                "uncertainty_level": ev_row.uncertainty_level,
                "date": "Unknown date" if ev_row.is_date_unknown else (ev_row.date_label or ev_row.event_date),
                "explanation": ev_row.explanation,
            },
        )
        for cid in (ev_row.related_claim_ids or []):
            edges.append({
                "source": f"claim:{cid}",
                "target": evt_node_id,
                "type": "REFERS_TO",
                "explanation": f"Condition event {code} is reconstructed from claim CL{cid:03d}.",
            })

    # Real DAPCR-computed relationships
    for r in rel_rows:
        if not r.target_type or not r.target_id:
            continue
        src = f"{r.source_type}:{r.source_id}"
        tgt = f"{r.target_type}:{r.target_id}"
        if src in seen_nodes and tgt in seen_nodes:
            edges.append({
                "source": src,
                "target": tgt,
                "type": r.relationship_type,
                "explanation": r.explanation,
            })

    return GraphPayload(nodes=nodes, edges=edges)


@router.get("/properties/{property_id}/reviews", response_model=List[ReviewRecordOut])
def list_property_reviews(
    property_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    return (
        db.query(ReviewRecord)
        .filter(ReviewRecord.property_id == property_id)
        .order_by(ReviewRecord.created_at.desc())
        .all()
    )
