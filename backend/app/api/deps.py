"""Reusable FastAPI dependencies: who is the caller, what may they do."""
import secrets
from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.tokens import decode_token
from app.models import Role, User
from app.services.audit import audit

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
UNAUTHORIZED = HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")


def verify_csrf(request: Request) -> None:
    """Double-submit check: header must match the csrf cookie (an attacker's site can't read it)."""
    cookie = request.cookies.get("csrf_token", "")
    header = request.headers.get("X-CSRF-Token", "")
    if not cookie or not secrets.compare_digest(cookie, header):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "CSRF check failed")


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Identify the caller from the httpOnly access cookie. The role is re-read from the
    database every time, never trusted from the token or the client."""
    if request.method not in SAFE_METHODS:
        verify_csrf(request)
    token = request.cookies.get("access_token")
    if not token:
        raise UNAUTHORIZED
    try:
        payload = decode_token(token, "access")
    except jwt.PyJWTError:
        raise UNAUTHORIZED from None
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise UNAUTHORIZED
    return user


def require_role(*allowed: Role) -> Callable[..., User]:
    """Dependency factory: `Depends(require_role(Role.admin))` -> 403 for everyone else."""
    def checker(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
        if user.role not in allowed:
            audit(db, user_id=user.id, role=user.role.value, action="rbac:denied",
                  status="denied", arguments={"needed": [r.value for r in allowed]})
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Forbidden")
        return user
    return checker
