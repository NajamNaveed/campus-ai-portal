import pytest
from sqlalchemy import select

from app.models import Student, User
from tests.conftest import demo_login

STUDENT_PATHS = ["/student/me", "/student/courses", "/student/grades", "/student/attendance", "/student/fees"]


@pytest.mark.parametrize("path", STUDENT_PATHS)
def test_anonymous_denied(sclient, path):
    assert sclient.get(path).status_code == 401


@pytest.mark.parametrize("path", STUDENT_PATHS)
@pytest.mark.parametrize("email", ["teacher1@campus.edu", "admin@campus.edu"])
def test_other_roles_denied(sclient, path, email):
    demo_login(sclient, email)
    assert sclient.get(path).status_code == 403


def test_student_sees_own_profile_and_courses(sclient):
    demo_login(sclient, "student1@campus.edu")
    assert sclient.get("/student/me").json()["roll_no"] == "2024-CS-001"
    assert len(sclient.get("/student/courses").json()) == 4


def test_grades_shape_and_math(sclient):
    demo_login(sclient, "student1@campus.edu")
    grades = sclient.get("/student/grades").json()
    assert len(grades) == 4
    for g in grades:
        assert g["total_marks"] == pytest.approx(sum(i["marks"] for i in g["items"]))
        assert 0 <= g["percentage"] <= 100


def test_students_see_different_data_and_no_idor(sclient, seeded_session):
    """No endpoint takes a student id, and extra query params are ignored."""
    demo_login(sclient, "student1@campus.edu")
    mine = sclient.get("/student/fees").json()
    other = seeded_session.scalar(select(Student).where(Student.roll_no == "2024-CS-002"))
    sneaky = sclient.get(f"/student/fees?student_id={other.id}").json()
    assert sneaky == mine  # the parameter changed nothing

    sclient.cookies.clear()
    demo_login(sclient, "student2@campus.edu")
    assert sclient.get("/student/me").json()["roll_no"] == "2024-CS-002"


def test_attendance_percentages_valid(sclient):
    demo_login(sclient, "student3@campus.edu")
    for a in sclient.get("/student/attendance").json():
        assert a["classes_held"] == 20 and 0 <= a["percentage"] <= 100


def test_each_student_gets_exactly_their_own_records(sclient, seeded_session):
    """Compare against the database: catches queries that forget the owner filter."""
    from app.models import Fee
    for n in (1, 2, 3):
        sclient.cookies.clear()
        demo_login(sclient, f"student{n}@campus.edu")
        fees = sclient.get("/student/fees").json()
        db_fee = seeded_session.scalar(select(Fee).where(Fee.student_id == n))
        assert len(fees) == 1
        assert fees[0]["amount_paid"] == db_fee.amount_paid
        assert len(sclient.get("/student/courses").json()) == 4
        assert len(sclient.get("/student/grades").json()) == 4
