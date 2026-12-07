import os

os.environ["SECRET_KEY"] = "test-secret-key-for-tests-only-0123456789"
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["APP_ENV"] = "development"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.db import Base, get_db  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, User  # noqa: E402

PASSWORD = "Test@12345"


@pytest.fixture()
def db_session():
    """Fresh in-memory database for every test."""
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as session:
        pw = hash_password(PASSWORD)
        session.add_all([
            User(email="admin@campus.edu", password_hash=pw, full_name="Admin", role=Role.admin),
            User(email="teacher@campus.edu", password_hash=pw, full_name="Teacher", role=Role.teacher),
            User(email="student@campus.edu", password_hash=pw, full_name="Student", role=Role.student),
            User(email="off@campus.edu", password_hash=pw, full_name="Off", role=Role.student, is_active=False),
        ])
        session.commit()
        yield session


@pytest.fixture()
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login(client: TestClient, email: str, password: str = PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})
