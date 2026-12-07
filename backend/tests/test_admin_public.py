import pytest
from sqlalchemy import select

from app.models import AuditLog, User
from tests.conftest import demo_login

ADMIN_GETS = ["/admin/stats", "/admin/fee-defaulters", "/admin/applications"]


@pytest.mark.parametrize("path", ADMIN_GETS)
@pytest.mark.parametrize("email", ["student1@campus.edu", "teacher1@campus.edu"])
def test_non_admin_denied(sclient, path, email):
    demo_login(sclient, email)
    assert sclient.get(path).status_code == 403


def test_stats(sclient):
    demo_login(sclient, "admin@campus.edu")
    s = sclient.get("/admin/stats").json()
    assert (s["admins"], s["teachers"], s["students"], s["courses"]) == (1, 2, 8, 4)


def test_defaulters_match_database_and_are_sorted(sclient):
    demo_login(sclient, "admin@campus.edu")
    d = sclient.get("/admin/fee-defaulters").json()
    assert all(x["outstanding"] > 0 for x in d)
    assert [x["outstanding"] for x in d] == sorted((x["outstanding"] for x in d), reverse=True)
    total = sclient.get("/admin/stats").json()["total_fees_outstanding"]
    assert total == pytest.approx(sum(x["outstanding"] for x in d))


def test_admin_deactivates_user_and_session_dies(sclient, seeded_session):
    # student logs in, admin disables them, student is locked out immediately
    from fastapi.testclient import TestClient
    from app.main import app
    student_client = TestClient(app)
    demo_login(student_client, "student1@campus.edu")
    assert student_client.get("/student/me").status_code == 200

    h = demo_login(sclient, "admin@campus.edu")
    uid = seeded_session.scalar(select(User.id).where(User.email == "student1@campus.edu"))
    assert sclient.patch(f"/admin/users/{uid}/active", headers=h, json={"is_active": False}).status_code == 200
    assert student_client.get("/student/me").status_code == 401
    assert student_client.post("/auth/refresh").status_code == 401
    assert seeded_session.scalar(select(AuditLog).where(AuditLog.action == "admin:set_user_active"))


def test_admin_cannot_deactivate_self(sclient, seeded_session):
    h = demo_login(sclient, "admin@campus.edu")
    me = seeded_session.scalar(select(User.id).where(User.email == "admin@campus.edu"))
    assert sclient.patch(f"/admin/users/{me}/active", headers=h, json={"is_active": False}).status_code == 400


def test_admin_write_needs_csrf(sclient, seeded_session):
    demo_login(sclient, "admin@campus.edu")
    assert sclient.patch("/admin/users/2/active", json={"is_active": False}).status_code == 403


# ---------- public / outsider ----------
def test_programs_are_public(sclient):
    r = sclient.get("/public/programs")
    assert r.status_code == 200 and len(r.json()) >= 3


def test_apply_works_then_duplicate_conflicts(sclient):
    body = {"applicant_name": "  Test   Applicant ", "email": "Applicant@Example.com", "program": "BBA"}
    assert sclient.post("/public/applications", json=body).status_code == 201
    assert sclient.post("/public/applications", json=body).status_code == 409


@pytest.mark.parametrize("body", [
    {"applicant_name": "A", "email": "a@b.com", "program": "BBA"},                      # name too short
    {"applicant_name": "Valid Name", "email": "not-an-email", "program": "BBA"},
    {"applicant_name": "Valid Name", "email": "a@b.com", "program": "Hacking 101"},     # unknown program
    {"applicant_name": "x" * 500, "email": "a@b.com", "program": "BBA"},
])
def test_bad_applications_rejected(sclient, body):
    assert sclient.post("/public/applications", json=body).status_code == 422


def test_admin_reviews_application(sclient):
    sclient.post("/public/applications", json={"applicant_name": "Sam Lee", "email": "sam@example.com",
                                               "program": "BS Data Science"})
    h = demo_login(sclient, "admin@campus.edu")
    apps = sclient.get("/admin/applications").json()
    assert apps[0]["status"] == "submitted"
    r = sclient.patch(f"/admin/applications/{apps[0]['id']}", headers=h, json={"status": "accepted"})
    assert r.json()["status"] == "accepted"
    assert sclient.patch(f"/admin/applications/{apps[0]['id']}", headers=h, json={"status": "hacked"}).status_code == 422
