"""Login, lockout, token issuing and refresh-token rotation."""
import secrets
from datetime import timedelta

import jwt
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.core.tokens import create_token, decode_token, utcnow
from app.models import RefreshToken, User
from app.services.audit import audit

# Used to burn the same CPU time when the email doesn't exist,
# so response time doesn't reveal which emails are registered.
_DUMMY_HASH = hash_password("dummy-password-for-timing")


def authenticate(db: Session, email: str, password: str) -> User | None:
    """Return the user on success, else None. Caller must show ONE generic error."""
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        verify_password(password, _DUMMY_HASH)
        audit(db, user_id=None, role="anonymous", action="auth:login",
              status="denied", arguments={"reason": "unknown_user"})
        return None

    now = utcnow()
    if user.locked_until and now >= user.locked_until:  # lock expired -> fresh start
        user.locked_until = None
        user.failed_logins = 0

    if user.locked_until:
        audit(db, user_id=user.id, role=user.role.value, action="auth:login",
              status="denied", arguments={"reason": "account_locked"})
        return None

    if not user.is_active or not verify_password(password, user.password_hash):
        user.failed_logins += 1
        reason = "inactive" if not user.is_active else "bad_password"
        if user.failed_logins >= settings.max_failed_logins:
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            reason = "locked_now"
        db.commit()
        audit(db, user_id=user.id, role=user.role.value, action="auth:login",
              status="denied", arguments={"reason": reason})
        return None

    user.failed_logins = 0
    user.locked_until = None
    db.commit()
    audit(db, user_id=user.id, role=user.role.value, action="auth:login", status="allowed")
    return user


def issue_tokens(db: Session, user: User) -> tuple[str, str, str]:
    """Create (access_jwt, refresh_jwt, csrf_token) and store the refresh token's id."""
    access, _, _ = create_token(user.id, "access", timedelta(minutes=settings.access_token_minutes))
    refresh, jti, exp = create_token(user.id, "refresh", timedelta(days=settings.refresh_token_days))
    db.add(RefreshToken(user_id=user.id, jti=jti, expires_at=exp))
    db.commit()
    return access, refresh, secrets.token_urlsafe(32)


def revoke_all_for_user(db: Session, user_id: int) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id).values(revoked=True))
    db.commit()


def rotate_refresh(db: Session, refresh_jwt: str) -> tuple[User, str, str, str] | None:
    """Exchange a valid refresh token for a new pair. Each refresh token works ONCE.
    If an already-used token shows up again, it was probably stolen: revoke everything."""
    try:
        payload = decode_token(refresh_jwt, "refresh")
    except jwt.PyJWTError:
        return None

    record = db.scalar(select(RefreshToken).where(RefreshToken.jti == payload["jti"]))
    if record is None:
        return None
    if record.revoked:  # reuse detected
        revoke_all_for_user(db, record.user_id)
        audit(db, user_id=record.user_id, role="unknown", action="auth:refresh",
              status="denied", arguments={"reason": "token_reuse_detected"})
        return None

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        return None

    record.revoked = True  # single use
    db.commit()
    access, refresh, csrf = issue_tokens(db, user)
    return user, access, refresh, csrf


def revoke_refresh(db: Session, refresh_jwt: str) -> None:
    try:
        payload = decode_token(refresh_jwt, "refresh")
    except jwt.PyJWTError:
        return
    db.execute(update(RefreshToken).where(RefreshToken.jti == payload["jti"]).values(revoked=True))
    db.commit()
