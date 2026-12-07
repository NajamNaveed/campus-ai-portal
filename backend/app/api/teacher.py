from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_role
from app.core.db import get_db
from app.models import Role, User
from app.schemas.portal import (
    AttendanceMark, ClassSummary, CourseOut, GradeUpsert, StudentInCourse, WriteResult,
)
from app.services import teacher_service as svc

router = APIRouter(prefix="/teacher", tags=["teacher"])
teacher_only = Depends(require_role(Role.teacher))


@router.get("/courses", response_model=list[CourseOut])
def courses(user: User = teacher_only, db: Session = Depends(get_db)):
    return svc.my_courses(db, user)


@router.get("/courses/{course_id}/students", response_model=list[StudentInCourse])
def students(course_id: int, user: User = teacher_only, db: Session = Depends(get_db)):
    return svc.course_students(db, user, course_id)


@router.get("/courses/{course_id}/summary", response_model=ClassSummary)
def summary(course_id: int, user: User = teacher_only, db: Session = Depends(get_db)):
    return svc.class_summary(db, user, course_id)


@router.post("/courses/{course_id}/attendance", response_model=WriteResult)
def mark_attendance(course_id: int, body: AttendanceMark,
                    user: User = teacher_only, db: Session = Depends(get_db)):
    return svc.mark_attendance(db, user, course_id, body)


@router.put("/courses/{course_id}/grades", response_model=WriteResult)
def upsert_grade(course_id: int, body: GradeUpsert,
                 user: User = teacher_only, db: Session = Depends(get_db)):
    return svc.upsert_grade(db, user, course_id, body)
