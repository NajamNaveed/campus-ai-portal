from sqlalchemy import select

from app.models import AuditLog, User
from tests.conftest import PASSWORD, login


def test_login_success_sets_secure_cookies(client):
    r = login(client, "student@campus.edu")
    assert r.status_code == 200
    body = r.json()
    assert body["user"]["email"] == "student@campus.edu"
    assert "password_hash" not in body["user"]
    cookies = r.headers.get_list("set-cookie")
    access = next(c for c in cookies if c.startswith("access_token="))
    assert "httponly" in access.lower() and "samesite=lax" in access.lower()
    csrf = next(c for c in cookies if c.startswith("csrf_token="))
    assert "httponly" not in csrf.lower()  # frontend must be able to read it


def test_wrong_password_and_unknown_user_give_same_error(client):
    a = login(client, "student@campus.edu", "wrong")
    b = login(client, "nobody@campus.edu", "wrong")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()  # no user enumeration


def test_inactive_user_cannot_login(client):
    assert login(client, "off@campus.edu").status_code == 401


def test_account_locks_after_5_failures_even_with_correct_password(client):
    for _ in range(5):
        assert login(client, "student@campus.edu", "bad").status_code == 401
    assert login(client, "student@campus.edu", PASSWORD).status_code == 401  # locked


def test_failed_login_is_audited(client, db_session):
    login(client, "student@campus.edu", "bad")
    row = db_session.scalar(select(AuditLog).where(AuditLog.action == "auth:login"))
    assert row.status == "denied" and row.arguments["reason"] == "bad_password"


def test_me_requires_authentication(client):
    assert client.get("/auth/me").status_code == 401


def test_me_returns_current_user(client):
    login(client, "teacher@campus.edu")
    assert client.get("/auth/me").json()["role"] == "teacher"


def test_forged_token_rejected(client):
    client.cookies.set("access_token", "not.a.jwt")
    assert client.get("/auth/me").status_code == 401


def test_refresh_rotates_and_old_token_is_dead(client):
    login(client, "student@campus.edu")
    old_refresh = client.cookies.get("refresh_token", path="/auth")
    assert client.post("/auth/refresh").status_code == 200
    new_refresh = client.cookies.get("refresh_token", path="/auth")
    assert new_refresh != old_refresh
    # replay the stolen old token
    client.cookies.set("refresh_token", old_refresh, path="/auth")
    assert client.post("/auth/refresh").status_code == 401
    # reuse detection revoked the whole family: even the new token no longer works
    client.cookies.set("refresh_token", new_refresh, path="/auth")
    assert client.post("/auth/refresh").status_code == 401


def test_logout_requires_csrf_and_revokes_session(client):
    csrf = login(client, "student@campus.edu").json()["csrf_token"]
    assert client.post("/auth/logout").status_code == 403           # no CSRF header
    assert client.post("/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert client.get("/auth/me").status_code == 401
    assert client.post("/auth/refresh").status_code == 401


def test_deactivated_user_loses_access_immediately(client, db_session):
    login(client, "student@campus.edu")
    user = db_session.scalar(select(User).where(User.email == "student@campus.edu"))
    user.is_active = False
    db_session.commit()
    assert client.get("/auth/me").status_code == 401
