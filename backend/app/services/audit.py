"""Audit trail. Called for auth events, denied access, and (later) every agent tool call."""
from sqlalchemy.orm import Session

from app.models import AuditLog


def audit(db: Session, *, user_id: int | None, role: str, action: str,
          status: str, arguments: dict | None = None) -> None:
    """Write one audit row and commit immediately so it survives request failures.
    Never pass passwords, tokens or other secrets in `arguments`."""
    db.add(AuditLog(user_id=user_id, role=role, action=action,
                    arguments=arguments, status=status))
    db.commit()
