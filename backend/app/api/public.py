from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.portal import ApplicationCreate, ProgramOut, WriteResult
from app.services import public_service as svc

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/programs", response_model=list[ProgramOut])
def programs():
    return svc.list_programs()


@router.post("/applications", response_model=WriteResult, status_code=status.HTTP_201_CREATED)
def apply(body: ApplicationCreate, db: Session = Depends(get_db)):
    return svc.submit_application(db, body)
