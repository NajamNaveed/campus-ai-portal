"""Teacher operations. A teacher may only touch courses assigned to them
(`_owned_course`), and only students enrolled in that course."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AccessDenied, BadRequest, NotFound
from app.models import Attendance, Course, Enrollment, Grade, Role, Student, Teacher, User
from app.schemas.portal import (
    AtRiskStudent, ClassSummary, CourseOut, GradeUpsert, AttendanceMark,
    StudentInCourse, WriteResult,
)
from app.services.audit import audit
from app.services.common import ensure_role, pct

# Simple, explainable rules. The ML at-risk model later replaces/augments these.
RISK_GRADE_BELOW = 50.0
RISK_ATTENDANCE_BELOW = 75.0


def _teacher(db: Session, actor: User) -> Teacher:
    ensure_role(actor, Role.teacher)
    t = db.scalar(select(Teacher).where(Teacher.user_id == actor.id))
    if t is None:
        raise NotFound("teacher profile not found")
    return t


def _owned_course(db: Session, actor: User, course_id: int) -> Course:
    teacher = _teacher(db, actor)
    course = db.get(Course, course_id)
    if course is None:
        raise NotFound("course not found")
    if course.teacher_id != teacher.id:
        audit(db, user_id=actor.id, role=actor.role.value, action="rbac:denied",
              status="denied", arguments={"reason": "not_course_owner", "course_id": course_id})
        raise AccessDenied("not your course")
    return course


def _roster(db: Session, course: Course) -> list[tuple[Enrollment, Student, User]]:
    stmt = (select(Enrollment, Student, User)
            .join(Student, Student.id == Enrollment.student_id)
            .join(User, User.id == Student.user_id)
            .where(Enrollment.course_id == course.id)
            .order_by(Student.roll_no))
    return [tuple(r) for r in db.execute(stmt).all()]  # type: ignore[misc]


def my_courses(db: Session, actor: User) -> list[CourseOut]:
    t = _teacher(db, actor)
    courses = db.scalars(select(Course).where(Course.teacher_id == t.id).order_by(Course.code)).all()
    return [CourseOut(id=c.id, code=c.code, title=c.title, credit_hours=c.credit_hours) for c in courses]


def course_students(db: Session, actor: User, course_id: int) -> list[StudentInCourse]:
    course = _owned_course(db, actor, course_id)
    return [StudentInCourse(student_id=s.id, roll_no=s.roll_no, full_name=u.full_name)
            for _, s, u in _roster(db, course)]


def mark_attendance(db: Session, actor: User, course_id: int, data: AttendanceMark) -> WriteResult:
    course = _owned_course(db, actor, course_id)
    if data.day > date.today():
        raise BadRequest("cannot mark attendance for a future date")
    enrollments = {e.student_id: e for e, _, _ in _roster(db, course)}
    ids = [r.student_id for r in data.records]
    if len(set(ids)) != len(ids):
        raise BadRequest("duplicate student in records")
    unknown = [i for i in ids if i not in enrollments]
    if unknown:
        raise BadRequest("some students are not enrolled in this course")

    for rec in data.records:
        enrollment = enrollments[rec.student_id]
        row = db.scalar(select(Attendance).where(Attendance.enrollment_id == enrollment.id,
                                                 Attendance.day == data.day))
        if row:
            row.present = rec.present
        else:
            db.add(Attendance(enrollment_id=enrollment.id, day=data.day, present=rec.present))
    db.commit()
    audit(db, user_id=actor.id, role=actor.role.value, action="teacher:mark_attendance",
          status="allowed", arguments={"course_id": course.id, "day": data.day.isoformat(),
                                       "records": len(data.records)})
    return WriteResult(detail=f"Attendance saved for {len(data.records)} students on {data.day}")


def upsert_grade(db: Session, actor: User, course_id: int, data: GradeUpsert) -> WriteResult:
    course = _owned_course(db, actor, course_id)
    enrollment = next((e for e, s, _ in _roster(db, course) if s.id == data.student_id), None)
    if enrollment is None:
        raise BadRequest("student is not enrolled in this course")

    row = db.scalar(select(Grade).where(Grade.enrollment_id == enrollment.id,
                                        Grade.component == data.component))
    old = None
    if row:
        old = {"marks": row.marks, "max_marks": row.max_marks}
        row.marks, row.max_marks = data.marks, data.max_marks
    else:
        db.add(Grade(enrollment_id=enrollment.id, component=data.component,
                     marks=data.marks, max_marks=data.max_marks))
    db.commit()
    # Grade changes are sensitive: log old and new values.
    audit(db, user_id=actor.id, role=actor.role.value, action="teacher:upsert_grade",
          status="allowed", arguments={"course_id": course.id, "student_id": data.student_id,
                                       "component": data.component, "old": old,
                                       "new": {"marks": data.marks, "max_marks": data.max_marks}})
    return WriteResult(detail=f"Saved {data.component}: {data.marks}/{data.max_marks}")


def class_summary(db: Session, actor: User, course_id: int) -> ClassSummary:
    course = _owned_course(db, actor, course_id)
    roster = _roster(db, course)
    at_risk: list[AtRiskStudent] = []
    grade_pcts: list[float] = []
    att_pcts: list[float] = []

    for enrollment, student, user in roster:
        grades = db.scalars(select(Grade).where(Grade.enrollment_id == enrollment.id)).all()
        att = db.scalars(select(Attendance).where(Attendance.enrollment_id == enrollment.id)).all()
        gp = pct(sum(g.marks for g in grades), sum(g.max_marks for g in grades))
        ap = pct(sum(1 for a in att if a.present), len(att))
        if gp is not None:
            grade_pcts.append(gp)
        if ap is not None:
            att_pcts.append(ap)

        reasons = []
        if gp is not None and gp < RISK_GRADE_BELOW:
            reasons.append(f"grades below {RISK_GRADE_BELOW:.0f}%")
        if ap is not None and ap < RISK_ATTENDANCE_BELOW:
            reasons.append(f"attendance below {RISK_ATTENDANCE_BELOW:.0f}%")
        if reasons:
            at_risk.append(AtRiskStudent(student_id=student.id, full_name=user.full_name,
                                         roll_no=student.roll_no, grade_percentage=gp,
                                         attendance_percentage=ap, reasons=reasons))

    avg = lambda xs: round(sum(xs) / len(xs), 1) if xs else None  # noqa: E731
    return ClassSummary(course_code=course.code, course_title=course.title, students=len(roster),
                        average_grade_percentage=avg(grade_pcts),
                        average_attendance_percentage=avg(att_pcts), at_risk=at_risk)
