from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.models import AuditLog, Course, Grade
from tests.conftest import demo_login


def course_id(session, code):
    return session.scalar(select(Course.id).where(Course.code == code))


def test_teacher_lists_only_own_courses(sclient):
    demo_login(sclient, "teacher1@campus.edu")
    codes = {c["code"] for c in sclient.get("/teacher/courses").json()}
    assert codes == {"CS301", "CS205"}


def test_students_cannot_use_teacher_endpoints(sclient):
    demo_login(sclient, "student1@campus.edu")
    assert sclient.get("/teacher/courses").status_code == 403


def test_cannot_read_another_teachers_course(sclient, seeded_session):
    demo_login(sclient, "teacher1@campus.edu")
    other = course_id(seeded_session, "MT201")  # belongs to teacher2
    for path in (f"/teacher/courses/{other}/students", f"/teacher/courses/{other}/summary"):
        assert sclient.get(path).status_code == 403
    denied = seeded_session.scalars(select(AuditLog).where(AuditLog.arguments["reason"].as_string() == "not_course_owner")).all()
    assert len(denied) == 2


def test_cannot_write_to_another_teachers_course(sclient, seeded_session):
    h = demo_login(sclient, "teacher1@campus.edu")
    other = course_id(seeded_session, "MT201")
    r = sclient.put(f"/teacher/courses/{other}/grades", headers=h,
                    json={"student_id": 1, "component": "final", "marks": 90, "max_marks": 100})
    assert r.status_code == 403
    r = sclient.post(f"/teacher/courses/{other}/attendance", headers=h,
                     json={"day": "2026-09-01", "records": [{"student_id": 1, "present": True}]})
    assert r.status_code == 403


def test_nonexistent_course_404(sclient):
    demo_login(sclient, "teacher1@campus.edu")
    assert sclient.get("/teacher/courses/9999/students").status_code == 404


def test_roster_has_eight_students(sclient, seeded_session):
    demo_login(sclient, "teacher1@campus.edu")
    cid = course_id(seeded_session, "CS301")
    assert len(sclient.get(f"/teacher/courses/{cid}/students").json()) == 8


def test_write_requires_csrf_header(sclient, seeded_session):
    demo_login(sclient, "teacher1@campus.edu")
    cid = course_id(seeded_session, "CS301")
    r = sclient.put(f"/teacher/courses/{cid}/grades",
                    json={"student_id": 1, "component": "final", "marks": 50, "max_marks": 100})
    assert r.status_code == 403


def test_upsert_grade_creates_then_updates_and_audits_old_value(sclient, seeded_session):
    h = demo_login(sclient, "teacher1@campus.edu")
    cid = course_id(seeded_session, "CS301")
    body = {"student_id": 1, "component": "Final", "marks": 40, "max_marks": 50}
    assert sclient.put(f"/teacher/courses/{cid}/grades", headers=h, json=body).status_code == 200
    body["marks"] = 45
    assert sclient.put(f"/teacher/courses/{cid}/grades", headers=h, json=body).status_code == 200
    rows = seeded_session.scalars(select(Grade).where(Grade.component == "final")).all()
    assert len(rows) == 1 and rows[0].marks == 45  # updated, not duplicated; name normalised
    last = seeded_session.scalars(select(AuditLog).where(AuditLog.action == "teacher:upsert_grade")
                                  .order_by(AuditLog.id.desc())).first()
    assert last.arguments["old"]["marks"] == 40 and last.arguments["new"]["marks"] == 45


@pytest.mark.parametrize("payload", [
    {"student_id": 1, "component": "final", "marks": 60, "max_marks": 50},       # marks > max
    {"student_id": 1, "component": "final", "marks": -1, "max_marks": 50},       # negative
    {"student_id": 1, "component": "x'; DROP TABLE grades;--", "marks": 1, "max_marks": 5},  # injection-style
    {"student_id": 1, "component": "final", "marks": 1, "max_marks": 0},         # zero max
])
def test_invalid_grade_payloads_rejected(sclient, seeded_session, payload):
    h = demo_login(sclient, "teacher1@campus.edu")
    cid = course_id(seeded_session, "CS301")
    assert sclient.put(f"/teacher/courses/{cid}/grades", headers=h, json=payload).status_code == 422


def test_cannot_grade_student_not_enrolled(sclient, seeded_session):
    h = demo_login(sclient, "teacher1@campus.edu")
    cid = course_id(seeded_session, "CS301")
    r = sclient.put(f"/teacher/courses/{cid}/grades", headers=h,
                    json={"student_id": 9999, "component": "final", "marks": 1, "max_marks": 5})
    assert r.status_code == 400


def test_mark_attendance_upserts(sclient, seeded_session):
    h = demo_login(sclient, "teacher1@campus.edu")
    cid = course_id(seeded_session, "CS301")
    day = (date(2026, 9, 1)).isoformat()  # already seeded day -> must update, not duplicate
    r = sclient.post(f"/teacher/courses/{cid}/attendance", headers=h,
                     json={"day": day, "records": [{"student_id": 1, "present": False}]})
    assert r.status_code == 200
    from app.models import Attendance, Enrollment
    enr = seeded_session.scalar(select(Enrollment).where(Enrollment.student_id == 1, Enrollment.course_id == cid))
    rows = seeded_session.scalars(select(Attendance).where(Attendance.enrollment_id == enr.id,
                                                           Attendance.day == date(2026, 9, 1))).all()
    assert len(rows) == 1 and rows[0].present is False


def test_attendance_rejects_future_date_and_duplicates(sclient, seeded_session):
    h = demo_login(sclient, "teacher1@campus.edu")
    cid = course_id(seeded_session, "CS301")
    future = (date.today() + timedelta(days=3)).isoformat()
    assert sclient.post(f"/teacher/courses/{cid}/attendance", headers=h,
                        json={"day": future, "records": [{"student_id": 1, "present": True}]}).status_code == 400
    dup = [{"student_id": 1, "present": True}, {"student_id": 1, "present": False}]
    assert sclient.post(f"/teacher/courses/{cid}/attendance", headers=h,
                        json={"day": "2026-09-01", "records": dup}).status_code == 400


def test_summary_flags_at_risk(sclient, seeded_session):
    h = demo_login(sclient, "teacher1@campus.edu")
    cid = course_id(seeded_session, "CS301")
    # force student 1 to fail
    for comp in ("quiz1", "midterm"):
        sclient.put(f"/teacher/courses/{cid}/grades", headers=h,
                    json={"student_id": 1, "component": comp, "marks": 1, "max_marks": 20})
    s = sclient.get(f"/teacher/courses/{cid}/summary").json()
    assert s["students"] == 8
    flagged = {x["student_id"]: x for x in s["at_risk"]}
    assert 1 in flagged and any("grades" in r for r in flagged[1]["reasons"])
