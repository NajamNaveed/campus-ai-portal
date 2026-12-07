from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.db import get_db
from app.models import AuditLog, Role, User
from app.schemas.auth import AuditLogOut, UserOut
from app.schemas.portal import (
    ActiveToggle, ApplicationOut, ApplicationStatusUpdate, DefaulterOut, StatsOut,
)
from app.services import admin_service as svc

router = APIRouter(prefix="/admin", tags=["admin"])
admin_only = Depends(require_role(Role.admin))


@router.get("/users", response_model=list[UserOut])
def list_users(user: User = admin_only, db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.id)).all()


@router.patch("/users/{user_id}/active", response_model=UserOut)
def set_active(user_id: int, body: ActiveToggle, user: User = admin_only, db: Session = Depends(get_db)):
    return svc.set_user_active(db, user, user_id, body.is_active)


@router.get("/audit-logs", response_model=list[AuditLogOut])
def recent_audit_logs(limit: int = 50, user: User = admin_only, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 200))
    return db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()


@router.get("/stats", response_model=StatsOut)
def stats(user: User = admin_only, db: Session = Depends(get_db)):
    return svc.stats(db, user)


@router.get("/fee-defaulters", response_model=list[DefaulterOut])
def fee_defaulters(term: str | None = None, user: User = admin_only, db: Session = Depends(get_db)):
    return svc.fee_defaulters(db, user, term)


@router.get("/applications", response_model=list[ApplicationOut])
def applications(status: str | None = None, user: User = admin_only, db: Session = Depends(get_db)):
    return svc.list_applications(db, user, status)


@router.patch("/applications/{application_id}", response_model=ApplicationOut)
def update_application(application_id: int, body: ApplicationStatusUpdate,
                       user: User = admin_only, db: Session = Depends(get_db)):
    return svc.update_application_status(db, user, application_id, body.status)
