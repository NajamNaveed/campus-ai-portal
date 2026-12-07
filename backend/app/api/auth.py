from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, verify_csrf
from app.core.config import settings
from app.core.db import get_db
from app.models import User
from app.schemas.auth import LoginRequest, LoginResponse, UserOut
from app.services import auth_service
from app.services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_cookies(response: Response, access: str, refresh: str, csrf: str) -> None:
    common = {"samesite": "lax", "secure": settings.is_production}
    response.set_cookie("access_token", access, httponly=True, path="/",
                        max_age=settings.access_token_minutes * 60, **common)
    # Refresh cookie is only sent to /auth/* endpoints, shrinking its exposure.
    response.set_cookie("refresh_token", refresh, httponly=True, path="/auth",
                        max_age=settings.refresh_token_days * 86400, **common)
    # Readable by frontend JS on purpose (double-submit CSRF token).
    response.set_cookie("csrf_token", csrf, httponly=False, path="/",
                        max_age=settings.refresh_token_days * 86400, **common)


def _clear_cookies(response: Response) -> None:
    for name, path in (("access_token", "/"), ("refresh_token", "/auth"), ("csrf_token", "/")):
        response.delete_cookie(name, path=path)


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = auth_service.authenticate(db, body.email, body.password)
    if user is None:  # one generic message for every failure reason
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    access, refresh, csrf = auth_service.issue_tokens(db, user)
    _set_cookies(response, access, refresh, csrf)
    return LoginResponse(user=UserOut.model_validate(user), csrf_token=csrf)


@router.post("/refresh", response_model=LoginResponse)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get("refresh_token")
    result = auth_service.rotate_refresh(db, token) if token else None
    if result is None:
        _clear_cookies(response)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired")
    user, access, new_refresh, csrf = result
    _set_cookies(response, access, new_refresh, csrf)
    return LoginResponse(user=UserOut.model_validate(user), csrf_token=csrf)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(verify_csrf)])
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    token = request.cookies.get("refresh_token")
    if token:
        auth_service.revoke_refresh(db, token)
    _clear_cookies(response)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user
