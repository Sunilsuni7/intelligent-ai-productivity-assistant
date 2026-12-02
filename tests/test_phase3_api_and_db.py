import io
import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from alembic import command
from alembic.config import Config

from app.main import app
from app.database.database import get_db, init_orm_db, create_tables
from app.models.orm import Base
from sqlalchemy.orm import sessionmaker


@pytest.fixture
def test_client(tmp_path):
    db_file = tmp_path / "phase3_test.db"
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
        yield client, engine
    app.dependency_overrides.clear()


def _auth_headers(client, email: str, session_id: str = "default"):
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": email.split("@")[0],
            "email": email,
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
    )
    if reg.status_code == 201:
        token = reg.json()["access_token"]
    else:
        login = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
        token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}", "X-Session-Id": session_id}


def test_health_and_db_connectivity(test_client):
    client, _ = test_client
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert data["database_dialect"] == "sqlite"


def test_alembic_upgrade_and_downgrade(tmp_path, monkeypatch):
    mig_db = tmp_path / "alembic_mig.db"
    db_url = f"sqlite:///{mig_db.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")
    eng = create_engine(db_url)
    tables = set(inspect(eng).get_table_names())
    assert {"users", "tasks", "reminders", "documents", "memories", "user_preferences", "device_connections"}.issubset(tables)

    command.downgrade(cfg, "base")
    tables_after = set(inspect(eng).get_table_names())
    assert "tasks" not in tables_after
    eng.dispose()


def test_tasks_crud_and_session_isolation(test_client):
    client, _ = test_client
    headers_a = _auth_headers(client, "task_a@example.com", "sess-a")
    headers_b = _auth_headers(client, "task_b@example.com", "sess-b")

    # Create task in session A
    r = client.post("/api/tasks", json={"title": "Session A Task", "priority": "high"}, headers=headers_a)
    assert r.status_code == 201
    task_id = r.json()["id"]

    # Session A sees it, Session B does not
    assert len(client.get("/api/tasks", headers=headers_a).json()) == 1
    assert len(client.get("/api/tasks", headers=headers_b).json()) == 0

    # Session B cannot update or delete Session A's task
    assert client.put(f"/api/tasks/{task_id}", json={"status": "completed"}, headers=headers_b).status_code == 404
    assert client.delete(f"/api/tasks/{task_id}", headers=headers_b).status_code == 404

    # Session A can complete and delete it
    upd = client.put(f"/api/tasks/{task_id}", json={"status": "completed"}, headers=headers_a)
    assert upd.status_code == 200
    assert upd.json()["status"] == "completed"
    assert client.delete(f"/api/tasks/{task_id}", headers=headers_a).status_code == 200


def test_reminders_crud_and_isolation(test_client):
    client, _ = test_client
    headers_a = _auth_headers(client, "rem_a@example.com", "rem-a")
    headers_b = _auth_headers(client, "rem_b@example.com", "rem-b")

    r = client.post(
        "/api/reminders",
        json={"title": "Standup", "reminder_date": "2026-12-03", "reminder_time": "10:00"},
        headers=headers_a,
    )
    assert r.status_code == 201
    rem_id = r.json()["id"]

    assert len(client.get("/api/reminders", headers=headers_a).json()) == 1
    assert len(client.get("/api/reminders", headers=headers_b).json()) == 0
    assert client.delete(f"/api/reminders/{rem_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/reminders/{rem_id}", headers=headers_a).status_code == 200


def test_memory_crud_sensitive_guard_and_isolation(test_client):
    client, _ = test_client
    headers_a = _auth_headers(client, "mem_a@example.com", "mem-a")
    headers_b = _auth_headers(client, "mem_b@example.com", "mem-b")

    # Sensitive info rejected
    bad = client.post("/api/memory", json={"content": "password=supersecret"}, headers=headers_a)
    assert bad.status_code == 400

    # Valid memory saved and isolated
    ok = client.post("/api/memory", json={"content": "Prefers dark mode", "category": "preference"}, headers=headers_a)
    assert ok.status_code == 201
    mem_id = ok.json()["id"]

    assert len(client.get("/api/memory", headers=headers_a).json()) == 1
    assert len(client.get("/api/memory", headers=headers_b).json()) == 0
    assert client.delete(f"/api/memory/{mem_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/memory/{mem_id}", headers=headers_a).status_code == 200


def test_documents_upload_summarize_ask_and_isolation(test_client):
    client, _ = test_client
    headers_a = _auth_headers(client, "doc_a@example.com", "doc-a")
    headers_b = _auth_headers(client, "doc_b@example.com", "doc-b")

    # Reject unsupported file type
    bad = client.post(
        "/api/documents/upload",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        headers=headers_a,
    )
    assert bad.status_code == 400

    # Upload valid TXT
    txt_bytes = b"FastAPI is a modern Python web framework. PostgreSQL provides ACID persistence."
    up = client.post(
        "/api/documents/upload",
        files={"file": ("notes.txt", io.BytesIO(txt_bytes), "text/plain")},
        headers=headers_a,
    )
    assert up.status_code == 201
    doc_id = up.json()["id"]

    assert len(client.get("/api/documents", headers=headers_a).json()) == 1
    assert len(client.get("/api/documents", headers=headers_b).json()) == 0

    # Summarize & Ask (works with Gemini or deterministic fallback)
    summ = client.post(f"/api/documents/{doc_id}/summarize", headers=headers_a)
    assert summ.status_code == 200
    assert "FastAPI" in summ.json()["summary"]

    ask = client.post(f"/api/documents/{doc_id}/ask", json={"question": "What provides ACID persistence?"}, headers=headers_a)
    assert ask.status_code == 200
    assert "PostgreSQL" in ask.json()["answer"]

    # Session B cannot delete Session A's document
    assert client.delete(f"/api/documents/{doc_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/documents/{doc_id}", headers=headers_a).status_code == 200


def test_analytics_preferences_and_chat_sessions(test_client):
    client, _ = test_client
    headers = _auth_headers(client, "prefs_user@example.com", "prefs-1")

    pref_get = client.get("/api/preferences", headers=headers)
    assert pref_get.status_code == 200
    assert pref_get.json()["email"] == "prefs_user@example.com"

    pref_put = client.put("/api/preferences", json={"display_name": "Alex", "speech_rate": 1.2}, headers=headers)
    assert pref_put.status_code == 200
    assert pref_put.json()["display_name"] == "Alex"

    ov = client.get("/api/analytics/overview", headers=headers)
    assert ov.status_code == 200
    assert "productivity_score" in ov.json()

    prod = client.get("/api/analytics/productivity", headers=headers)
    assert prod.status_code == 200
    assert len(prod.json()["series"]) == 7

    sess = client.post("/api/chat/sessions", json={"id": "prefs-1", "title": "My Session"}, headers=headers)
    assert sess.status_code == 201
    assert len(client.get("/api/chat/sessions", headers=headers).json()) == 1


def test_gemini_retry_on_503_and_no_retry_on_401(monkeypatch):
    from unittest.mock import MagicMock
    from app.ai import assistant

    monkeypatch.setattr(assistant.time, "sleep", lambda _: None)
    monkeypatch.setattr(assistant, "GEMINI_MAX_RETRIES", 2)

    mock_client = MagicMock()
    ok_resp = MagicMock()
    ok_resp.text = "Recovered response"
    mock_client.models.generate_content.side_effect = [
        Exception("503 UNAVAILABLE"),
        ok_resp,
    ]
    monkeypatch.setattr(assistant, "client", mock_client)

    text_out, err = assistant.generate_gemini_response("hi")
    assert err is None
    assert text_out == "Recovered response"
    assert mock_client.models.generate_content.call_count == 2

    # Permanent 401 error must NOT retry
    mock_client.models.generate_content.reset_mock()
    mock_client.models.generate_content.side_effect = Exception("401 API_KEY_INVALID")
    text_out, err = assistant.generate_gemini_response("hi")
    assert text_out is None
    assert "invalid" in err.lower()
    assert mock_client.models.generate_content.call_count == 1
