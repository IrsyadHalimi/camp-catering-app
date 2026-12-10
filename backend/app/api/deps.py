import secrets
from typing import Set

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token, hash_password
from app.core.sso_verifier import is_rs256_token, verify_rs256_token
from app.db.session import get_db
from app.models import Department, Role, RolePermission, Site, User, UserRole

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
    perms.update(getattr(user, "_sso_permissions", set()))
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


def _resolve_or_jit_sso_user(db: Session, claims: dict) -> User:
    email = (claims.get("email") or "").strip().lower()
    emp_code = (claims.get("employee_code") or "").strip().upper()
    conds = []
    if email:
        conds.append(User.email == email)
    if emp_code:
        conds.append(User.employee_code == emp_code)
    q = db.query(User).options(
        joinedload(User.site),
        joinedload(User.department),
        joinedload(User.user_roles).joinedload(UserRole.role),
    )
    user = q.filter(or_(*conds)).first() if conds else None
    if not user:
        site = db.query(Site).filter(Site.code == claims.get("site_code")).first() if claims.get("site_code") else None
        dept = (
            db.query(Department).filter(Department.code == claims.get("department_code")).first()
            if claims.get("department_code")
            else None
        )
        user = User(
            employee_code=emp_code or f"SSO-{secrets.token_hex(3).upper()}",
            full_name=claims.get("full_name") or email or "SSO User",
            email=email or f"{emp_code.lower()}@mining.co.id",
            password_hash=hash_password(secrets.token_urlsafe(24)),
            site_id=site.id if site else None,
            department_id=dept.id if dept else None,
            is_active=True,
        )
        db.add(user)
        db.commit()
        user = q.filter(User.id == user.id).first()
    user._sso_permissions = set(claims.get("permissions") or [])
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Please sign in.",
        )
    raw = credentials.credentials
    if is_rs256_token(raw):
        try:
            claims = verify_rs256_token(raw)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired SSO access token. Please sign in again.",
            )
        user = _resolve_or_jit_sso_user(db, claims)
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account is inactive.")
        return user

    try:
        payload = decode_access_token(raw)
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
