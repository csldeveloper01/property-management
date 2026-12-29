"""
Field Inspection workflow API with strict backend-enforced RBAC and state transitions.

States:
  ASSIGNED -> IN_PROGRESS -> DRAFT -> SUBMITTED -> UNDER_REVIEW -> REVISION_REQUIRED | ACCEPTED -> COMPLETED
  REVISION_REQUIRED -> IN_PROGRESS / DRAFT -> SUBMITTED

Rules:
  - Only ADMINISTRATOR and REVIEWER can create/assign inspections.
  - Inspectors can only view, edit, and submit their OWN assigned inspections.
  - Inspectors cannot self-assign or approve their own findings.
  - Inspector observations remain distinct from reviewer-verified DAPCR findings.
"""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Inspection, Investigation, Property, PropertyAssignment, User
from app.schemas import (
    InspectionCreate,
    InspectionDraftUpdate,
    InspectionOut,
    InspectionReviewAction,
)
from app.security import (
    ROLE_ADMIN,
    ROLE_INSPECTOR,
    ROLE_REVIEWER,
    assert_property_access,
    get_accessible_property_ids,
    get_current_user,
)
from app.services.analysis_service import log_audit

router = APIRouter(prefix="/inspections", tags=["Inspections"])

DEFAULT_CHECKLIST = [
    {"item": "Verify physical access & unit identity", "checked": False, "note": ""},
    {"item": "Inspect reported room / surface condition", "checked": False, "note": ""},
    {"item": "Document dated photographs if permitted", "checked": False, "note": ""},
    {"item": "Record visible damage extent & measurements", "checked": False, "note": ""},
]

VALID_INSPECTOR_EDIT_STATES = {"ASSIGNED", "IN_PROGRESS", "DRAFT", "REVISION_REQUIRED"}
VALID_REVIEW_TRANSITIONS = {
    "SUBMITTED": {"UNDER_REVIEW", "REVISION_REQUIRED", "ACCEPTED"},
    "UNDER_REVIEW": {"REVISION_REQUIRED", "ACCEPTED", "COMPLETED"},
    "ACCEPTED": {"COMPLETED"},
}


def _enrich(db: Session, row: Inspection) -> InspectionOut:
    out = InspectionOut.model_validate(row)
    insp = db.query(User).filter(User.id == row.inspector_id).first()
    prop = db.query(Property).filter(Property.id == row.property_id).first()
    if insp:
        out.inspector_email = insp.email
        out.inspector_name = insp.full_name
    if prop:
        out.property_name = prop.name
    return out


@router.get("", response_model=List[InspectionOut])
def list_inspections(
    property_id: Optional[int] = Query(None),
    investigation_id: Optional[int] = Query(None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Inspection)
    if user.role == ROLE_INSPECTOR:
        # Inspectors see ONLY their own assigned inspections
        q = q.filter(Inspection.inspector_id == user.id)
    else:
        accessible = get_accessible_property_ids(db, user)
        if accessible is not None:
            if not accessible:
                return []
            q = q.filter(Inspection.property_id.in_(accessible))

    if property_id is not None:
        q = q.filter(Inspection.property_id == property_id)
    if investigation_id is not None:
        q = q.filter(Inspection.investigation_id == investigation_id)

    rows = q.order_by(Inspection.updated_at.desc()).all()
    return [_enrich(db, r) for r in rows]


@router.post("", response_model=InspectionOut, status_code=status.HTTP_201_CREATED)
def create_inspection(
    payload: InspectionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role not in (ROLE_ADMIN, ROLE_REVIEWER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Administrators and Reviewers can assign inspections.",
        )

    assert_property_access(db, user, payload.property_id)
    prop = db.query(Property).filter(Property.id == payload.property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    if payload.investigation_id is not None:
        inv = (
            db.query(Investigation)
            .filter(Investigation.id == payload.investigation_id, Investigation.property_id == payload.property_id)
            .first()
        )
        if not inv:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Specified investigation does not belong to this property.",
            )

    inspector = db.query(User).filter(User.id == payload.inspector_id, User.is_active == True).first()
    if not inspector or inspector.role != ROLE_INSPECTOR:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned user must be an active INSPECTOR account.",
        )

    # Ensure inspector has property access so they can view the property & upload evidence
    existing_assign = (
        db.query(PropertyAssignment)
        .filter(
            PropertyAssignment.property_id == payload.property_id,
            PropertyAssignment.user_id == inspector.id,
        )
        .first()
    )
    if not existing_assign:
        db.add(
            PropertyAssignment(
                property_id=payload.property_id,
                user_id=inspector.id,
                assignment_role=ROLE_INSPECTOR,
            )
        )

    count = db.query(Inspection).filter(Inspection.property_id == payload.property_id).count()
    row = Inspection(
        inspection_code=f"INS-{payload.property_id:02d}-{count + 1:02d}",
        property_id=payload.property_id,
        investigation_id=payload.investigation_id,
        inspector_id=inspector.id,
        assigned_by_id=user.id,
        title=payload.title.strip(),
        instructions=payload.instructions.strip() if payload.instructions else None,
        status="ASSIGNED",
        inspection_date=payload.inspection_date.strip() if payload.inspection_date else None,
        checklist=payload.checklist if payload.checklist is not None else DEFAULT_CHECKLIST,
    )
    db.add(row)
    db.flush()

    log_audit(
        db,
        action="INSPECTION_ASSIGNED",
        entity_type="inspection",
        property_id=payload.property_id,
        investigation_id=payload.investigation_id,
        entity_id=row.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Assigned inspection {row.inspection_code} ('{row.title}') to {inspector.email}.",
    )
    db.commit()
    db.refresh(row)
    return _enrich(db, row)


@router.get("/{inspection_id}", response_model=InspectionOut)
def get_inspection(
    inspection_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inspection not found.")
    if user.role == ROLE_INSPECTOR and row.inspector_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not assigned to this inspection.")
    assert_property_access(db, user, row.property_id)
    return _enrich(db, row)


@router.put("/{inspection_id}/draft", response_model=InspectionOut)
def save_inspection_draft(
    inspection_id: int,
    payload: InspectionDraftUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inspection not found.")
    if user.role != ROLE_INSPECTOR or row.inspector_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned Inspector can edit this inspection draft.",
        )
    if row.status not in VALID_INSPECTOR_EDIT_STATES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot edit inspection while status is '{row.status}'.",
        )

    if payload.inspection_date is not None:
        row.inspection_date = payload.inspection_date.strip() or None
    if payload.observations is not None:
        row.observations = payload.observations
    if payload.checklist is not None:
        row.checklist = payload.checklist
    row.status = payload.status or "DRAFT"

    log_audit(
        db,
        action="INSPECTION_DRAFT_SAVED",
        entity_type="inspection",
        property_id=row.property_id,
        investigation_id=row.investigation_id,
        entity_id=row.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Saved draft for inspection {row.inspection_code} (status={row.status}).",
    )
    db.commit()
    db.refresh(row)
    return _enrich(db, row)


@router.post("/{inspection_id}/submit", response_model=InspectionOut)
def submit_inspection(
    inspection_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inspection not found.")
    if user.role != ROLE_INSPECTOR or row.inspector_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the assigned Inspector can submit this inspection.",
        )
    if row.status not in VALID_INSPECTOR_EDIT_STATES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Inspection cannot be submitted from status '{row.status}'.",
        )
    if not (row.observations and row.observations.strip()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Observations are required before submitting an inspection report.",
        )

    row.status = "SUBMITTED"
    row.submitted_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="INSPECTION_SUBMITTED",
        entity_type="inspection",
        property_id=row.property_id,
        investigation_id=row.investigation_id,
        entity_id=row.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Inspector submitted {row.inspection_code} for review.",
    )
    db.commit()
    db.refresh(row)
    return _enrich(db, row)


@router.post("/{inspection_id}/review", response_model=InspectionOut)
def review_inspection(
    inspection_id: int,
    payload: InspectionReviewAction,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role not in (ROLE_ADMIN, ROLE_REVIEWER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Reviewers or Administrators can review submitted inspections.",
        )
    row = db.query(Inspection).filter(Inspection.id == inspection_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inspection not found.")
    assert_property_access(db, user, row.property_id)

    allowed = VALID_REVIEW_TRANSITIONS.get(row.status, set())
    if payload.decision not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transition from '{row.status}' to '{payload.decision}'.",
        )

    row.status = payload.decision
    row.review_feedback = payload.review_feedback
    row.reviewed_by_id = user.id
    row.reviewed_at = datetime.now(timezone.utc)

    log_audit(
        db,
        action="INSPECTION_REVIEWED",
        entity_type="inspection",
        property_id=row.property_id,
        investigation_id=row.investigation_id,
        entity_id=row.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Reviewer updated inspection {row.inspection_code} to {row.status}.",
    )
    db.commit()
    db.refresh(row)
    return _enrich(db, row)
