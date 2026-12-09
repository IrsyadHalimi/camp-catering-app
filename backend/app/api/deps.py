from typing import Set

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Role, RolePermission, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def get_user_permissions(db: Session, user: User) -> Set[str]:
    rows = (
        db.query(UserRole)
        .options(joinedload(UserRole.role).joinedload(Role.role_permissions).joinedload(RolePermission.permission))
        .filter(UserRole.user_id == user.id)
        .all()
    )
    perms: Set[str] = set()
    for ur in rows:
        if not ur.role:
            continue
        for rp in ur.role.role_permissions:
            if rp.permission:
                perms.add(rp.permission.code)
    return perms


def serialize_user(db: Session, user: User) -> dict:
    perms = sorted(get_user_permissions(db, user))
    roles = [
        {"id": ur.role.id, "code": ur.role.code, "name": ur.role.name}
        for ur in user.user_roles
        if ur.role
    ]
    return {
        "id": user.id,
        "employee_code": user.employee_code,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "site_id": user.site_id,
        "site_name": user.site.name if user.site else None,
        "department_id": user.department_id,
        "department_name": user.department.name if user.department else None,
        "is_active": user.is_active,
        "roles": roles,
        "permissions": perms,
    }


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    try:
        payload = decode_access_token(credentials.credentials)
        if payload.get("type") != "access":
            raise ValueError("Invalid token type")
        user_id = payload.get("sub")
        if not user_id:
            raise ValueError("Missing subject")
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token. Please sign in again.",
        )

    user = (
        db.query(User)
        .options(
            joinedload(User.site),
            joinedload(User.department),
            joinedload(User.user_roles).joinedload(UserRole.role),
        )
        .filter(User.id == user_id)
        .first()
    )
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or no longer exists.",
        )
    return user


def require_permission(*required_codes: str):
    def dependency(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        perms = get_user_permissions(db, current_user)
        if "*" in perms:
            return current_user
        if not any(code in perms for code in required_codes):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Required: {', '.join(required_codes)}",
            )
        return current_user

    return dependency
