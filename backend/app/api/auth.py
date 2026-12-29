from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Property, PropertyAssignment, User
from app.schemas import (
    PropertyAssignmentCreate,
    PropertyAssignmentOut,
    TokenResponse,
    UserLogin,
    UserOut,
    UserRegister,
)
from app.security import (
    ROLE_ADMIN,
    assert_property_access,
    create_access_token,
    get_current_user,
    hash_password,
    require_permission,
    verify_password,
)
from app.services.analysis_service import log_audit

router = APIRouter(tags=["Authentication & Access Control"])


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegister, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.flush()

    log_audit(
        db,
        action="USER_REGISTERED",
        entity_type="user",
        entity_id=user.id,
        user_id=user.id,
        user_email=user.email,
        message=f"Registered new user '{user.full_name}' ({user.role}).",
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.JWT_EXPIRE_MINUTES,
        user=UserOut.model_validate(user),
    )


@router.post("/auth/login", response_model=TokenResponse)
def login_user(payload: UserLogin, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    log_audit(
        db,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
        user_id=user.id,
        user_email=user.email,
        message=f"User signed in ({user.role}).",
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, user.email, user.role)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.JWT_EXPIRE_MINUTES,
        user=UserOut.model_validate(user),
    )


@router.post("/auth/logout")
def logout_user(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    log_audit(
        db,
        action="USER_LOGOUT",
        entity_type="user",
        entity_id=user.id,
        user_id=user.id,
        user_email=user.email,
        message="User signed out.",
    )
    db.commit()
    return {"message": "Signed out successfully."}


@router.get("/auth/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return user


@router.get("/admin/users", response_model=List[UserOut])
def list_users(
    _admin: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    return db.query(User).order_by(User.created_at.desc()).all()


@router.put("/admin/users/{user_id}", response_model=UserOut)
def update_user_admin(
    user_id: int,
    payload: dict,
    admin: User = Depends(require_permission("users:manage")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    allowed_roles = {"ADMINISTRATOR", "REVIEWER", "PROPERTY_OWNER", "INSPECTOR", "TENANT"}
    if "role" in payload and payload["role"] in allowed_roles:
        target.role = payload["role"]
    if "is_active" in payload and isinstance(payload["is_active"], bool):
        target.is_active = payload["is_active"]
    if "full_name" in payload and isinstance(payload["full_name"], str) and payload["full_name"].strip():
        target.full_name = payload["full_name"].strip()
    log_audit(
        db,
        action="USER_UPDATED",
        entity_type="user",
        entity_id=target.id,
        user_id=admin.id,
        user_email=admin.email,
        message=f"Updated user '{target.email}' (role={target.role}, active={target.is_active}).",
    )
    db.commit()
    db.refresh(target)
    return target


@router.get("/properties/{property_id}/assignments", response_model=List[PropertyAssignmentOut])
def list_assignments(
    property_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    assert_property_access(db, user, property_id)
    rows = (
        db.query(PropertyAssignment)
        .filter(PropertyAssignment.property_id == property_id)
        .all()
    )
    output: List[PropertyAssignmentOut] = []
    for r in rows:
        u = db.query(User).filter(User.id == r.user_id).first()
        item = PropertyAssignmentOut.model_validate(r)
        if u:
            item.user_email = u.email
            item.user_name = u.full_name
            item.user_role = u.role
        output.append(item)
    return output


@router.post(
    "/properties/{property_id}/assignments",
    response_model=PropertyAssignmentOut,
    status_code=status.HTTP_201_CREATED,
)
def assign_user_to_property(
    property_id: int,
    payload: PropertyAssignmentCreate,
    admin: User = Depends(require_permission("properties:assign")),
    db: Session = Depends(get_db),
):
    prop = db.query(Property).filter(Property.id == property_id).first()
    if not prop:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    target = db.query(User).filter(User.id == payload.user_id).first()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target user not found.")

    existing = (
        db.query(PropertyAssignment)
        .filter(
            PropertyAssignment.property_id == property_id,
            PropertyAssignment.user_id == target.id,
        )
        .first()
    )
    if existing:
        existing.assignment_role = payload.assignment_role
        assignment = existing
    else:
        assignment = PropertyAssignment(
            property_id=property_id,
            user_id=target.id,
            assignment_role=payload.assignment_role,
        )
        db.add(assignment)

    db.flush()
    log_audit(
        db,
        action="PROPERTY_USER_ASSIGNED",
        entity_type="property",
        property_id=property_id,
        entity_id=property_id,
        user_id=admin.id,
        user_email=admin.email,
        message=f"Assigned {target.email} ({target.role}) to property '{prop.name}'.",
    )
    db.commit()
    db.refresh(assignment)

    out = PropertyAssignmentOut.model_validate(assignment)
    out.user_email = target.email
    out.user_name = target.full_name
    out.user_role = target.role
    return out


@router.delete("/properties/{property_id}/assignments/{user_id}", status_code=status.HTTP_200_OK)
def remove_user_assignment(
    property_id: int,
    user_id: int,
    admin: User = Depends(require_permission("properties:assign")),
    db: Session = Depends(get_db),
):
    """Revoke a user's access to a property without deleting historical evidence or audit records."""
    assignment = (
        db.query(PropertyAssignment)
        .filter(
            PropertyAssignment.property_id == property_id,
            PropertyAssignment.user_id == user_id,
        )
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Assignment not found.")

    target = db.query(User).filter(User.id == user_id).first()
    db.delete(assignment)
    log_audit(
        db,
        action="PROPERTY_USER_UNASSIGNED",
        entity_type="property",
        property_id=property_id,
        entity_id=property_id,
        user_id=admin.id,
        user_email=admin.email,
        message=f"Revoked property #{property_id} assignment for {target.email if target else f'user #{user_id}'}.",
    )
    db.commit()
    return {"message": "Assignment revoked.", "property_id": property_id, "user_id": user_id}
