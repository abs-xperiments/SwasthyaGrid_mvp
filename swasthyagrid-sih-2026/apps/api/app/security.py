"""JWT authentication and role-based access control."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import Role, User

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

# Who may commit an operational action. Read access is deliberately broader than
# write access: any authenticated operator can see the capacity picture, but only
# accountable roles can approve a recommendation that changes hospital state.
APPROVAL_ROLES = {
    Role.ADMINISTRATOR,
    Role.BED_MANAGER,
    Role.NURSING_LEAD,
    Role.EMERGENCY_COORDINATOR,
}
DISTRICT_ROLES = {Role.ADMINISTRATOR, Role.DISTRICT_OPERATOR}


def verify_password(plain: str, hashed: str) -> bool:
    return _pwd.verify(plain, hashed)


def create_access_token(user: User) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": user.username,
        "uid": user.id,
        "role": user.role.value,
        "name": user.full_name,
        "hospital_id": user.hospital_id,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expiry_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def authenticate(db: Session, username: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.username == username, User.active.is_(True)))
    if user and verify_password(password, user.password_hash):
        return user
    return None


def current_user(token: str | None = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sign in required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_error
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise credentials_error from exc

    user = db.get(User, payload.get("uid", ""))
    if user is None or not user.active:
        raise credentials_error
    return user


def require_roles(*roles: Role) -> Callable[[User], User]:
    """Dependency factory enforcing that the caller holds one of `roles`."""
    allowed = set(roles)

    def _guard(user: User = Depends(current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role {user.role.value} is not authorised for this action. "
                    f"Requires one of: {', '.join(sorted(r.value for r in allowed))}."
                ),
            )
        return user

    return _guard
