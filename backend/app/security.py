"""
Authentication, password hashing (bcrypt), JWT management, and centralized RBAC.

Supported Roles:
  - ADMINISTRATOR
  - PROPERTY_OWNER
  - TENANT
  - INSPECTOR
  - REVIEWER  (Property Manager / Reviewer)
"""

from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Set

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db

ROLE_ADMIN = "ADMINISTRATOR"
ROLE_OWNER = "PROPERTY_OWNER"
ROLE_TENANT = "TENANT"
ROLE_INSPECTOR = "INSPECTOR"
ROLE_REVIEWER = "REVIEWER"

ALL_ROLES: List[str] = [
    ROLE_ADMIN,
    ROLE_OWNER,
    ROLE_TENANT,
    ROLE_INSPECTOR,
    ROLE_REVIEWER,
]

# Centralized Role Permission Matrix
ROLE_PERMISSIONS: Dict[str, Set[str]] = {
    ROLE_ADMIN: {
        "users:manage",
        "properties:create", "properties:read", "properties:update", "properties:archive", "properties:assign",
        "investigations:create", "investigations:read", "investigations:analyze",
        "evidence:upload", "evidence:read", "evidence:extract", "evidence:review",
        "claims:create", "claims:review",
        "contradictions:read", "contradictions:review",
        "recommendations:read", "recommendations:update",
        "reports:generate", "reports:read",
        "system:config",
    },
    ROLE_REVIEWER: {
        "properties:create", "properties:read", "properties:update",
        "investigations:create", "investigations:read", "investigations:analyze",
        "evidence:upload", "evidence:read", "evidence:extract", "evidence:review",
        "claims:create", "claims:review",
        "contradictions:read", "contradictions:review",
        "recommendations:read", "recommendations:update",
        "reports:generate", "reports:read",
    },
    ROLE_OWNER: {
        "properties:create", "properties:read", "properties:update",
        "investigations:create", "investigations:read", "investigations:analyze",
        "evidence:upload", "evidence:read", "evidence:extract",
        "claims:create",
        "contradictions:read",
        "recommendations:read",
        "reports:generate", "reports:read",
    },
    ROLE_INSPECTOR: {
        "properties:read",
        "investigations:read", "investigations:analyze",
        "evidence:upload", "evidence:read", "evidence:extract",
        "claims:create",
        "contradictions:read",
        "recommendations:read",
        "reports:read",
    },
    ROLE_TENANT: {
        "properties:read",
        "investigations:read",
        "evidence:upload", "evidence:read",
        "claims:create",
        "contradictions:read",
        "recommendations:read",
        "reports:read",
    },
}


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())


def hash_password(plain_password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False


def create_access_token(user_id: int, email: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired. Please sign in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    token_param: Optional[str] = Query(None, alias="token"),
    db: Session = Depends(get_db),
):
    from app.models import User

    token = credentials.credentials if credentials and credentials.credentials else token_param
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    payload = decode_access_token(token)
    user_id_raw = payload.get("sub")
    if not user_id_raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token payload.")

    user = db.query(User).filter(User.id == int(user_id_raw), User.is_active == True).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user account not found or deactivated.",
        )
    return user


def require_permission(permission: str):
    def _dep(user=Depends(get_current_user)):
        if not has_permission(user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' does not have permission '{permission}'.",
            )
        return user

    return _dep


def get_accessible_property_ids(db: Session, user) -> Optional[Set[int]]:
    """
    Returns None if user can access ALL properties (ADMINISTRATOR).
    Otherwise returns the set of property IDs explicitly assigned to the user
    or owned/created by the user.
    """
    if user.role == ROLE_ADMIN:
        return None
    from app.models import Property, PropertyAssignment

    assigned = {
        row.property_id
        for row in db.query(PropertyAssignment.property_id)
        .filter(PropertyAssignment.user_id == user.id)
        .all()
    }
    owned = {
        row.id
        for row in db.query(Property.id)
        .filter(Property.owner_id == user.id)
        .all()
    }
    return assigned | owned


def assert_property_access(db: Session, user, property_id: int) -> None:
    """Enforce backend property-level access control."""
    accessible = get_accessible_property_ids(db, user)
    if accessible is not None and property_id not in accessible:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this property.",
        )
