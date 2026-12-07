"""Student read operations. A student can ONLY ever see their own records:
every query is filtered by the student row that belongs to the acting user, and there
is no student_id parameter anywhere, so one student cannot ask for another's data."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.models import Attendance, Course, Enrollment, Fee, Grade, Role, Student, User
from app.schemas.portal import (
    CourseAttendance, CourseGrades, CourseOut, FeeOut, GradeItem, StudentProfile,
)
from app.services.common import ensure_role, pct


def _me(db: Session, actor: User) -> Student:
    ensure_role(actor, Role.student)
    student = db.scalar(select(Student).where(Student.user_id == actor.id))
    if student is None:
        raise NotFound("student profile not found")
    return student


def _my_enrollments(db: Session, student: Student) -> list[tuple[Enrollment, Course]]:
    stmt = (select(Enrollment, Course)
            .join(Course, Course.id == Enrollment.course_id)
            .where(Enrollment.student_id == student.id)
            .order_by(Course.code))
    return [(e, c) for e, c in db.execute(stmt).all()]


def profile(db: Session, actor: User) -> StudentProfile:
    s = _me(db, actor)
    return StudentProfile(full_name=actor.full_name, email=actor.email,
                          roll_no=s.roll_no, program=s.program, semester=s.semester)


def my_courses(db: Session, actor: User) -> list[CourseOut]:
    s = _me(db, actor)
    return [CourseOut(id=c.id, code=c.code, title=c.title, credit_hours=c.credit_hours)
            for _, c in _my_enrollments(db, s)]


def my_grades(db: Session, actor: User) -> list[CourseGrades]:
    s = _me(db, actor)
    result = []
    for enrollment, course in _my_enrollments(db, s):
        grades = db.scalars(select(Grade).where(Grade.enrollment_id == enrollment.id)
                            .order_by(Grade.id)).all()
        total = sum(g.marks for g in grades)
        total_max = sum(g.max_marks for g in grades)
        result.append(CourseGrades(
            course_code=course.code, course_title=course.title, term=enrollment.term,
            items=[GradeItem(component=g.component, marks=g.marks, max_marks=g.max_marks) for g in grades],
            total_marks=total, total_max=total_max, percentage=pct(total, total_max)))
    return result


def my_attendance(db: Session, actor: User) -> list[CourseAttendance]:
    s = _me(db, actor)
    result = []
    for enrollment, course in _my_enrollments(db, s):
        rows = db.scalars(select(Attendance).where(Attendance.enrollment_id == enrollment.id)).all()
        present = sum(1 for r in rows if r.present)
        result.append(CourseAttendance(course_code=course.code, course_title=course.title,
                                       classes_held=len(rows), present=present,
                                       percentage=pct(present, len(rows))))
    return result


def my_fees(db: Session, actor: User) -> list[FeeOut]:
    s = _me(db, actor)
    fees = db.scalars(select(Fee).where(Fee.student_id == s.id).order_by(Fee.due_date)).all()
    today = date.today()
    return [FeeOut(term=f.term, amount_due=f.amount_due, amount_paid=f.amount_paid,
                   outstanding=f.amount_due - f.amount_paid, due_date=f.due_date,
                   overdue=f.amount_paid < f.amount_due and f.due_date < today)
            for f in fees]
