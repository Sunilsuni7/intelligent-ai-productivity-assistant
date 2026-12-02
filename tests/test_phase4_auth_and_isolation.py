import io
from datetime import timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from alembic import command
from alembic.config import Config

from app.main import app
from app.auth.security import create_access_token, hash_password, verify_password
from app.database.database import get_db
from app.models.orm import Base, User


@pytest.fixture
def auth_client(tmp_path):
    db_file = tmp_path / "phase4_auth.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSessionLocal
    app.dependency_overrides.clear()


def _register_user(client, name: str, email: str, password: str = "StrongPass1!"):
    return client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
    )


def test_password_hashing_and_verification():
    hashed = hash_password("SecretPass99!")
    assert hashed != "SecretPass99!"
    assert hashed.startswith("$2")
    assert verify_password("SecretPass99!", hashed) is True
    assert verify_password("WrongPass99!", hashed) is False


def test_registration_validation_and_duplicate_email(auth_client):
    client, _ = auth_client

    # Weak password rejected (422)
    weak = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice",
            "email": "alice@example.com",
            "password": "weak",
            "confirm_password": "weak",
        },
    )
    assert weak.status_code == 422

    # Mismatched passwords rejected (422)
    mismatch = client.post(
        "/api/auth/register",
        json={
            "full_name": "Alice",
            "email": "alice@example.com",
            "password": "StrongPass1!",
            "confirm_password": "OtherPass1!",
        },
    )
    assert mismatch.status_code == 422

    # Valid registration -> 201
    ok = _register_user(client, "Alice", "alice@example.com")
    assert ok.status_code == 201
    data = ok.json()
    assert data["access_token"]
    assert data["user"]["email"] == "alice@example.com"
    assert "hashed_password" not in data["user"]

    # Duplicate email -> 409
    dup = _register_user(client, "Alice Two", "alice@example.com")
    assert dup.status_code == 409


def test_login_logout_and_token_expiration(auth_client):
    client, SessionLocal = auth_client
    _register_user(client, "Bob", "bob@example.com", "BobPass123!")

    # Invalid password -> 401
    bad_login = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    # Valid login -> 200
    good_login = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "BobPass123!"})
    assert good_login.status_code == 200
    token = good_login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # /api/auth/me works with valid token
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "bob@example.com"

    # Unauthenticated request to protected endpoint -> 401
    assert client.get("/api/tasks").status_code == 401
    assert client.get("/api/auth/me").status_code == 401

    # Logout revokes token -> subsequent use returns 401
    out = client.post("/api/auth/logout", headers=headers)
    assert out.status_code == 200
    assert client.get("/api/auth/me", headers=headers).status_code == 401

    # Expired token -> 401
    db = SessionLocal()
    bob = db.query(User).filter(User.email == "bob@example.com").first()
    db.close()
    expired = create_access_token(bob.id, bob.email, expires_delta=timedelta(seconds=-5))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_cross_user_data_isolation_across_all_resources(auth_client):
    client, _ = auth_client
    reg_a = _register_user(client, "User A", "usera@example.com").json()
    reg_b = _register_user(client, "User B", "userb@example.com").json()

    # Both users use the exact same X-Session-Id ("default") to prove user_id isolation
    headers_a = {"Authorization": f"Bearer {reg_a['access_token']}", "X-Session-Id": "default"}
    headers_b = {"Authorization": f"Bearer {reg_b['access_token']}", "X-Session-Id": "default"}

    # Tasks
    t_a = client.post("/api/tasks", json={"title": "User A Secret Task", "priority": "high"}, headers=headers_a).json()
    assert len(client.get("/api/tasks", headers=headers_a).json()) == 1
    assert len(client.get("/api/tasks", headers=headers_b).json()) == 0
    assert client.put(f"/api/tasks/{t_a['id']}", json={"status": "completed"}, headers=headers_b).status_code == 404
    assert client.delete(f"/api/tasks/{t_a['id']}", headers=headers_b).status_code == 404

    # Reminders
    r_a = client.post(
        "/api/reminders",
        json={"title": "User A Reminder", "reminder_date": "2026-12-05", "reminder_time": "09:00"},
        headers=headers_a,
    ).json()
    assert len(client.get("/api/reminders", headers=headers_b).json()) == 0
    assert client.delete(f"/api/reminders/{r_a['id']}", headers=headers_b).status_code == 404

    # Memories
    m_a = client.post("/api/memory", json={"content": "User A private fact"}, headers=headers_a).json()
    assert len(client.get("/api/memory", headers=headers_b).json()) == 0
    assert client.delete(f"/api/memory/{m_a['id']}", headers=headers_b).status_code == 404

    # Documents
    d_a = client.post(
        "/api/documents/upload",
        files={"file": ("secret.txt", io.BytesIO(b"Confidential A"), "text/plain")},
        headers=headers_a,
    ).json()
    assert len(client.get("/api/documents", headers=headers_b).json()) == 0
    assert client.post(f"/api/documents/{d_a['id']}/summarize", headers=headers_b).status_code == 404
    assert client.delete(f"/api/documents/{d_a['id']}", headers=headers_b).status_code == 404

    # Analytics & Preferences
    assert client.get("/api/analytics/overview", headers=headers_a).json()["total_tasks"] == 1
    assert client.get("/api/analytics/overview", headers=headers_b).json()["total_tasks"] == 0
    assert client.get("/api/preferences", headers=headers_b).json()["email"] == "userb@example.com"


def test_alembic_0002_upgrade_and_downgrade(tmp_path, monkeypatch):
    mig_db = tmp_path / "alembic_p4.db"
    db_url = f"sqlite:///{mig_db.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")
    eng = create_engine(db_url)
    insp = inspect(eng)
    assert "revoked_tokens" in insp.get_table_names()
    assert any(c["name"] == "user_id" for c in insp.get_columns("tasks"))

    command.downgrade(cfg, "0001_initial_schema")
    insp_after = inspect(eng)
    assert "revoked_tokens" not in insp_after.get_table_names()
    eng.dispose()
