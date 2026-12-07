from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.db import get_db
from app.models import Role, User
from app.schemas.portal import CourseAttendance, CourseGrades, CourseOut, FeeOut, StudentProfile
from app.services import student_service as svc

router = APIRouter(prefix="/student", tags=["student"])
student_only = Depends(require_role(Role.student))


@router.get("/me", response_model=StudentProfile)
def profile(user: User = student_only, db: Session = Depends(get_db)):
    return svc.profile(db, user)


@router.get("/courses", response_model=list[CourseOut])
def courses(user: User = student_only, db: Session = Depends(get_db)):
    return svc.my_courses(db, user)


@router.get("/grades", response_model=list[CourseGrades])
def grades(user: User = student_only, db: Session = Depends(get_db)):
    return svc.my_grades(db, user)


@router.get("/attendance", response_model=list[CourseAttendance])
def attendance(user: User = student_only, db: Session = Depends(get_db)):
    return svc.my_attendance(db, user)


@router.get("/fees", response_model=list[FeeOut])
def fees(user: User = student_only, db: Session = Depends(get_db)):
    return svc.my_fees(db, user)
