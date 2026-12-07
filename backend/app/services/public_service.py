"""Operations open to anyone (the 'outsider' role): programme info and applying."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.catalog import PROGRAMS
from app.core.errors import Conflict
from app.models import Application
from app.schemas.portal import ApplicationCreate, ProgramOut, WriteResult
from app.services.audit import audit


def list_programs() -> list[ProgramOut]:
    return [ProgramOut(**p) for p in PROGRAMS]


def submit_application(db: Session, data: ApplicationCreate) -> WriteResult:
    email = data.email.lower()
    exists = db.scalar(select(Application.id).where(Application.email == email,
                                                    Application.program == data.program,
                                                    Application.status.in_(["submitted", "under_review"])))
    if exists:
        raise Conflict("an application for this program is already pending")
    db.add(Application(applicant_name=data.applicant_name, email=email, program=data.program))
    db.commit()
    audit(db, user_id=None, role="outsider", action="public:submit_application",
          status="allowed", arguments={"program": data.program})  # no PII in the log
    return WriteResult(detail="Application received. We will contact you by email.")
