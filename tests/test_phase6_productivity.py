import json
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from alembic import command
from alembic.config import Config

from app.main import app
from app.database.database import get_db
from app.models.orm import Base


@pytest.fixture
def p6_client(tmp_path, monkeypatch):
    db_file = tmp_path / "phase6_test.db"
    monkeypatch.setattr("app.database.database.DB_PATH", db_file)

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
        yield client
    app.dependency_overrides.clear()


def _headers(client, email: str):
    r = client.post(
        "/api/auth/register",
        json={
            "full_name": email.split("@")[0],
            "email": email,
            "password": "StrongPass1!",
            "confirm_password": "StrongPass1!",
        },
    )
    return {"Authorization": f"Bearer {r.json()['access_token']}", "X-Session-Id": "default"}


def test_unauthorized_rejected_on_phase6_endpoints(p6_client):
    assert p6_client.get("/api/notifications").status_code == 401
    assert p6_client.get("/api/calendar").status_code == 401


def test_task_advanced_crud_filtering_sorting_overdue_and_duplicates(p6_client):
    h = _headers(p6_client, "p6_tasks@example.com")
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    yesterday = (today - timedelta(days=1)).isoformat()
    tomorrow = (today + timedelta(days=1)).isoformat()

    # Create urgent overdue task and low future task
    t1 = p6_client.post(
        "/api/tasks",
        json={"title": "Urgent Audit", "priority": "urgent", "status": "in_progress", "category": "Finance", "due_date": yesterday, "due_time": "09:30"},
        headers=h,
    )
    assert t1.status_code == 201
    assert t1.json()["due_time"] == "09:30"

    # Duplicate active task rejected (409)
    dup = p6_client.post("/api/tasks", json={"title": "Urgent Audit", "priority": "high"}, headers=h)
    assert dup.status_code == 409

    t2 = p6_client.post(
        "/api/tasks",
        json={"title": "Read Docs", "priority": "low", "category": "Learning", "due_date": tomorrow},
        headers=h,
    )
    assert t2.status_code == 201

    # Filter overdue_only
    overdue = p6_client.get("/api/tasks?overdue_only=true", headers=h).json()
    assert len(overdue) == 1 and overdue[0]["title"] == "Urgent Audit"

    # Sort by priority asc (urgent first)
    by_prio = p6_client.get("/api/tasks?sort_by=priority&sort_order=asc", headers=h).json()
    assert by_prio[0]["priority"] == "urgent"

    # Complete and reopen
    tid = t1.json()["id"]
    comp = p6_client.put(f"/api/tasks/{tid}", json={"status": "completed"}, headers=h).json()
    assert comp["status"] == "completed" and comp["completed_at"] is not None
    reopen = p6_client.put(f"/api/tasks/{tid}", json={"status": "pending"}, headers=h).json()
    assert reopen["status"] == "pending" and reopen["completed_at"] is None


def test_recurring_reminders_dismiss_and_duplicate_prevention(p6_client):
    h = _headers(p6_client, "p6_rem@example.com")

    r = p6_client.post(
        "/api/reminders",
        json={"title": "Weekly Sync", "reminder_date": "2026-12-07", "reminder_time": "10:00", "recurrence": "weekly"},
        headers=h,
    )
    assert r.status_code == 201
    rid = r.json()["id"]

    # Duplicate pending reminder rejected (409)
    dup = p6_client.post(
        "/api/reminders",
        json={"title": "Weekly Sync", "reminder_date": "2026-12-07", "reminder_time": "10:00"},
        headers=h,
    )
    assert dup.status_code == 409

    # Completing weekly reminder schedules next week (2026-12-14) once
    p6_client.put(f"/api/reminders/{rid}", json={"status": "completed"}, headers=h)
    all_rems = p6_client.get("/api/reminders", headers=h).json()
    pending_next = [x for x in all_rems if x["status"] == "pending"]
    assert len(pending_next) == 1
    assert pending_next[0]["reminder_date"] == "2026-12-14"

    # Dismissing the new one schedules 2026-12-21
    p6_client.put(f"/api/reminders/{pending_next[0]['id']}", json={"status": "dismissed"}, headers=h)
    all_rems2 = p6_client.get("/api/reminders", headers=h).json()
    pending_next2 = [x for x in all_rems2 if x["status"] == "pending"]
    assert len(pending_next2) == 1
    assert pending_next2[0]["reminder_date"] == "2026-12-21"


def test_notifications_calendar_dashboard_and_isolation(p6_client):
    h_a = _headers(p6_client, "p6_notif_a@example.com")
    h_b = _headers(p6_client, "p6_notif_b@example.com")

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    yesterday = (today - timedelta(days=1)).isoformat()
    today_str = today.isoformat()

    p6_client.post("/api/tasks", json={"title": "Overdue A", "priority": "high", "due_date": yesterday}, headers=h_a)
    p6_client.post("/api/tasks", json={"title": "Today A", "priority": "medium", "due_date": today_str}, headers=h_a)
    p6_client.post("/api/reminders", json={"title": "Rem Today A", "reminder_date": today_str, "reminder_time": "15:00"}, headers=h_a)

    # Notifications synced without duplicates across repeated calls
    n1 = p6_client.get("/api/notifications", headers=h_a).json()
    n2 = p6_client.get("/api/notifications", headers=h_a).json()
    assert n1["unread_count"] == 2
    assert len(n1["notifications"]) == len(n2["notifications"]) == 2

    # User B sees 0 notifications and cannot mark/dismiss User A's notification
    assert p6_client.get("/api/notifications", headers=h_b).json()["unread_count"] == 0
    nid = n1["notifications"][0]["id"]
    assert p6_client.post(f"/api/notifications/{nid}/read", headers=h_b).status_code == 404
    assert p6_client.delete(f"/api/notifications/{nid}", headers=h_b).status_code == 404

    # User A marks read & dismisses
    p6_client.post(f"/api/notifications/{nid}/read", headers=h_a)
    assert p6_client.get("/api/notifications", headers=h_a).json()["unread_count"] == 1
    p6_client.delete(f"/api/notifications/{nid}", headers=h_a)
    assert len(p6_client.get("/api/notifications", headers=h_a).json()["notifications"]) == 1

    # Calendar endpoint
    cal = p6_client.get(f"/api/calendar?start_date={yesterday}&end_date={today_str}", headers=h_a).json()
    assert len(cal["items"]) == 3
    assert any(i["visual_status"] == "overdue" for i in cal["items"])
    assert len(p6_client.get(f"/api/calendar?start_date={yesterday}&end_date={today_str}", headers=h_b).json()["items"]) == 0

    # Dashboard overview accuracy
    ov = p6_client.get("/api/analytics/overview", headers=h_a).json()
    assert ov["total_tasks"] == 2
    assert ov["overdue_tasks"] == 1
    assert len(ov["today_schedule"]) == 2


def test_ai_productivity_tools_phase6(p6_client):
    h = _headers(p6_client, "p6_ai@example.com")
    today_str = datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()
    yesterday = (datetime.now(ZoneInfo("Asia/Kolkata")).date() - timedelta(days=1)).isoformat()

    p6_client.post("/api/tasks", json={"title": "Fix Prod Bug", "priority": "urgent", "due_date": yesterday}, headers=h)
    p6_client.post("/api/tasks", json={"title": "Write Summary", "priority": "low", "due_date": today_str}, headers=h)

    suggest_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{"type": "tool", "tool_name": "suggest_next_task", "arguments": {}}],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(suggest_plan, None)):
        res = p6_client.post("/api/chat", json={"message": "Which task should I complete first?"}, headers=h).json()
        assert res["success"] is True
        assert "Fix Prod Bug" in res["message"]

    overdue_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{"type": "tool", "tool_name": "list_overdue_tasks", "arguments": {}}],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(overdue_plan, None)):
        res_ov = p6_client.post("/api/chat", json={"message": "Which tasks are overdue?"}, headers=h).json()
        assert "Fix Prod Bug" in res_ov["message"]


def test_alembic_0004_upgrade_and_downgrade(tmp_path, monkeypatch):
    mig_db = tmp_path / "alembic_p6.db"
    db_url = f"sqlite:///{mig_db.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config("alembic.ini")
    cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(cfg, "head")
    eng = create_engine(db_url)
    insp = inspect(eng)
    assert "notifications" in insp.get_table_names()
    assert any(c["name"] == "due_time" for c in insp.get_columns("tasks"))
    assert any(c["name"] == "recurrence" for c in insp.get_columns("reminders"))

    command.downgrade(cfg, "0003_pending_confirmations")
    insp_after = inspect(eng)
    assert "notifications" not in insp_after.get_table_names()
    eng.dispose()
