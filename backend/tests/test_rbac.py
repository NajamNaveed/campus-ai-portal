import pytest
from sqlalchemy import select

from app.models import AuditLog
from tests.conftest import login

ADMIN_ENDPOINTS = ["/admin/users", "/admin/audit-logs"]


@pytest.mark.parametrize("path", ADMIN_ENDPOINTS)
def test_anonymous_gets_401(client, path):
    assert client.get(path).status_code == 401


@pytest.mark.parametrize("path", ADMIN_ENDPOINTS)
@pytest.mark.parametrize("email", ["student@campus.edu", "teacher@campus.edu"])
def test_non_admin_gets_403(client, path, email):
    login(client, email)
    assert client.get(path).status_code == 403


def test_denied_access_is_audited(client, db_session):
    login(client, "student@campus.edu")
    client.get("/admin/users")
    row = db_session.scalar(select(AuditLog).where(AuditLog.action == "rbac:denied"))
    assert row is not None and row.role == "student"


def test_admin_can_list_users_without_secrets(client):
    login(client, "admin@campus.edu")
    r = client.get("/admin/users")
    assert r.status_code == 200 and len(r.json()) == 4
    assert all("password_hash" not in u and "totp_secret" not in u for u in r.json())


def test_admin_can_read_audit_log(client):
    login(client, "admin@campus.edu")
    r = client.get("/admin/audit-logs")
    assert r.status_code == 200 and any(x["action"] == "auth:login" for x in r.json())
