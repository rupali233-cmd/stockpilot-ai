"""Human JWT authentication + RBAC and Agent API-key authentication."""

from datetime import datetime, timedelta, timezone
import hashlib
from typing import Callable

import bcrypt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from backend.config import settings
from backend.database import get_db
from backend.models import AgentAPIKey, User

bearer_scheme = HTTPBearer(auto_error=False)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), hashed_password.encode("utf-8")
        )
    except Exception:
        return False


def hash_api_key(raw_key: str) -> str:
    """Hash an agent API key using SHA-256."""
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()


def create_access_token(user: User) -> str:
    """Create a signed JWT token containing user id, username, and role."""
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role,
        "exp": expire,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    """Authenticate a human user by username and password."""
    user = db.query(User).filter(User.username == username, User.is_active.is_(True)).first()
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT token and return the active User."""
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication token.",
        )
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        user_id = int(payload.get("sub", "0"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        )

    user = db.query(User).filter(User.id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive.",
        )
    return user


def require_human_roles(*allowed_roles: str) -> Callable[[User], User]:
    """FastAPI dependency enforcing human RBAC roles."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{current_user.role}' is not authorized. Required: {', '.join(allowed_roles)}.",
            )
        return current_user

    return _checker


def get_current_agent(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AgentAPIKey:
    """Validate agent API key from X-API-Key header or Bearer token."""
    raw_key = x_api_key or (credentials.credentials if credentials else None)
    if not raw_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing agent API key. Provide X-API-Key header or Bearer token.",
        )

    key_hash = hash_api_key(raw_key.strip())
    agent = (
        db.query(AgentAPIKey)
        .filter(AgentAPIKey.key_hash == key_hash, AgentAPIKey.is_active.is_(True))
        .first()
    )
    if not agent:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked agent API key.",
        )

    agent.last_used_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(agent)
    return agent


def require_agent_permission(permission: str) -> Callable[[AgentAPIKey], AgentAPIKey]:
    """FastAPI dependency enforcing fine-grained agent permissions."""

    def _checker(agent: AgentAPIKey = Depends(get_current_agent)) -> AgentAPIKey:
        perms = {p.strip() for p in agent.permissions.split(",") if p.strip()}
        if permission not in perms:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Agent '{agent.agent_name}' (role={agent.role}) lacks required permission '{permission}'.",
            )
        return agent

    return _checker
