from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.db import get_db
from app.models import AuditLog, Role, User
from app.schemas.auth import AuditLogOut, UserOut

router = APIRouter(prefix="/admin", tags=["admin"],
                   dependencies=[Depends(require_role(Role.admin))])


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)):
    return db.scalars(select(User).order_by(User.id)).all()


@router.get("/audit-logs", response_model=list[AuditLogOut])
def recent_audit_logs(limit: int = 50, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 200))
    return db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)).all()
