from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    ConditionClaim,
    Contradiction,
    Evidence,
    Investigation,
    Property,
    PropertyAssignment,
    User,
)
from app.schemas import PropertyCreate, PropertyOut, PropertyUpdate
from app.security import (
    ROLE_ADMIN,
    assert_property_access,
    get_accessible_property_ids,
    get_current_user,
    require_permission,
)
from app.services.analysis_service import log_audit

router = APIRouter(prefix="/properties", tags=["Properties"])


def _enrich_property(db: Session, prop: Property) -> PropertyOut:
    data = PropertyOut.model_validate(prop)
    data.evidence_count = db.query(Evidence).filter(Evidence.property_id == prop.id).count()
    data.claim_count = db.query(ConditionClaim).filter(ConditionClaim.property_id == prop.id).count()
    data.contradiction_count = db.query(Contradiction).filter(Contradiction.property_id == prop.id).count()
    data.investigation_count = db.query(Investigation).filter(Investigation.property_id == prop.id).count()
    return data


@router.get("", response_model=List[PropertyOut])
def list_properties(
    status_filter: Optional[str] = Query(None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    accessible = get_accessible_property_ids(db, user)
    q = db.query(Property)
    if accessible is not None:
        if not accessible:
            return []
        q = q.filter(Property.id.in_(accessible))
    if status_filter:
        q = q.filter(Property.status == status_filter.upper())
    rows = q.order_by(Property.created_at.desc()).all()
    return [_enrich_property(db, r) for r in rows]


@router.post("", response_model=PropertyOut, status_code=status.HTTP_201_CREATED)
def create_property(
    payload: PropertyCreate,
    user: User = Depends(require_permission("properties:create")),
    db: Session = Depends(get_db),
):
    prop = Property(
        name=payload.name.strip(),
        address=payload.address.strip(),
        property_type=payload.property_type.strip(),
        description=payload.description.strip() if payload.description else None,
        status="ACTIVE",
        owner_id=user.id,
    )
    db.add(prop)
    db.flush()

    # Automatically assign creator to property for non-admin roles
    if user.role != ROLE_ADMIN:
        db.add(
            PropertyAssignment(
                property_id=prop.id,
                user_id=user.id,
                assignment_role=user.role,
            )
        )

    log_audit(
        db,
        action="PROPERTY_CREATED",
        entity_type="property",
        property_id=prop.id,
        entity_id=prop.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Created property '{prop.name}'.",
    )
    db.commit()
    db.refresh(prop)
    return _enrich_property(db, prop)


@router.get("/{property_id}", response_model=PropertyOut)
def get_property(
    property_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    return _enrich_property(db, prop)


@router.put("/{property_id}", response_model=PropertyOut)
def update_property(
    property_id: int,
    payload: PropertyUpdate,
    user: User = Depends(require_permission("properties:update")),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    if payload.name is not None:
        prop.name = payload.name.strip()
    if payload.address is not None:
        prop.address = payload.address.strip()
    if payload.property_type is not None:
        prop.property_type = payload.property_type.strip()
    if payload.description is not None:
        prop.description = payload.description.strip() if payload.description else None
    if payload.status is not None:
        prop.status = payload.status
    log_audit(
        db,
        action="PROPERTY_UPDATED",
        entity_type="property",
        property_id=prop.id,
        entity_id=prop.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Updated property '{prop.name}' (status: {prop.status}).",
    )
    db.commit()
    db.refresh(prop)
    return _enrich_property(db, prop)


@router.delete("/{property_id}", status_code=status.HTTP_200_OK)
def archive_or_delete_property(
    property_id: int,
    permanent: bool = Query(False, description="If true, permanently delete record instead of archiving."),
    user: User = Depends(require_permission("properties:archive")),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")

    if permanent:
        name = prop.name
        db.delete(prop)
        log_audit(
            db,
            action="PROPERTY_DELETED",
            entity_type="property",
            property_id=None,
            entity_id=property_id,
            user_id=user.id,
            user_email=user.email,
            message=f"Permanently deleted property '{name}'.",
        )
        db.commit()
        return {"message": f"Property '{name}' permanently deleted.", "id": property_id}

    prop.status = "ARCHIVED"
    log_audit(
        db,
        action="PROPERTY_ARCHIVED",
        entity_type="property",
        property_id=prop.id,
        entity_id=prop.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Archived property '{prop.name}'.",
    )
    db.commit()
    return {"message": f"Property '{prop.name}' archived.", "id": property_id, "status": "ARCHIVED"}
