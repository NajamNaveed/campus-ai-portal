"""JWT creation/validation. Two token types: short-lived 'access', longer 'refresh'."""
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings

ALGORITHM = "HS256"


def utcnow() -> datetime:
    """Naive UTC time (matches the naive DateTime columns in our models)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def create_token(user_id: int, token_type: str, lifetime: timedelta) -> tuple[str, str, datetime]:
    """Return (encoded_jwt, jti, expires_at). jti = unique token id."""
    jti = secrets.token_urlsafe(16)
    expires_at = utcnow() + lifetime
    payload = {
        "sub": str(user_id),
        "type": token_type,
        "jti": jti,
        "exp": expires_at.replace(tzinfo=timezone.utc),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM), jti, expires_at


def decode_token(token: str, expected_type: str) -> dict:
    """Validate signature + expiry + type. Raises jwt.PyJWTError on any problem."""
    payload = jwt.decode(
        token, settings.secret_key, algorithms=[ALGORITHM],  # pin algorithm: blocks 'alg=none' tricks
        options={"require": ["exp", "sub", "jti", "type"]},
    )
    if payload["type"] != expected_type:
        raise jwt.InvalidTokenError("wrong token type")
    return payload
