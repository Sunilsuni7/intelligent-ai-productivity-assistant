import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.agent.executor import execute_tool
from app.agent.tool_registry import get_tool
from app.database.database import SessionLocal
from app.main import app
from app.models.orm import Document, PCMetricSnapshot, ToolActivity


def _register(client: TestClient, email: str, name: str = "Phase 9 User"):
    res = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "StrongPassword!123",
            "confirm_password": "StrongPassword!123",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()["access_token"], res.json()["user"]["id"]


def test_phase9_analytics_auth_validation_and_empty_state():
    client = TestClient(app)

    # Unauthenticated requests rejected
    for ep in (
        "/api/analytics/dashboard",
        "/api/analytics/tasks",
        "/api/analytics/reminders",
        "/api/analytics/ai",
        "/api/analytics/documents",
        "/api/analytics/pc",
    ):
        assert client.get(ep).status_code == 401

    uid = uuid.uuid4().hex[:8]
    tok, _ = _register(client, f"p9_empty_{uid}@example.com")
    h = {"Authorization": f"Bearer {tok}"}

    # Empty state returns real zeros and monitoring_available=False (never fabricated)
    res = client.get("/api/analytics/dashboard", headers=h)
    assert res.status_code == 200
    body = res.json()
    assert body["productivity"]["total_tasks"] == 0
    assert body["productivity"]["completion_rate"] == 0.0
    assert body["ai_usage"]["total_tool_invocations"] == 0
    assert body["documents"]["total_documents"] == 0
    assert body["pc_performance"]["monitoring_available"] is False
    assert body["pc_performance"]["averages"]["cpu_percent"] is None

    # Invalid date ranges rejected with 400
    assert client.get("/api/analytics/dashboard?range=bogus", headers=h).status_code == 400
    assert client.get("/api/analytics/dashboard?range=custom", headers=h).status_code == 400
    assert (
        client.get(
            "/api/analytics/dashboard?range=custom&start_date=2026-12-10&end_date=2026-12-01",
            headers=h,
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/api/analytics/dashboard?range=custom&start_date=not-a-date&end_date=2026-12-01",
            headers=h,
        ).status_code
        == 400
    )


def test_phase9_analytics_aggregation_isolation_and_ai_fallback():
    client = TestClient(app)
    uid = uuid.uuid4().hex[:8]
    tok_a, user_a_id = _register(client, f"p9_a_{uid}@example.com", "P9 User A")
    tok_b, _ = _register(client, f"p9_b_{uid}@example.com", "P9 User B")
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    yesterday = (date.today() - timedelta(days=1)).isoformat()
    today = date.today().isoformat()

    # Create 2 tasks for User A (1 completed, 1 overdue urgent)
    t1 = client.post(
        "/api/tasks",
        headers=h_a,
        json={"title": f"P9 Done {uid}", "priority": "high", "category": "work"},
    ).json()
    client.put(f"/api/tasks/{t1['id']}", headers=h_a, json={"status": "completed"})

    client.post(
        "/api/tasks",
        headers=h_a,
        json={"title": f"P9 Overdue {uid}", "priority": "urgent", "due_date": yesterday, "category": "ops"},
    )

    # Create 2 reminders (1 completed, 1 upcoming)
    r1 = client.post(
        "/api/reminders",
        headers=h_a,
        json={"title": f"P9 Rem Done {uid}", "reminder_date": today, "reminder_time": "10:00"},
    ).json()
    client.put(f"/api/reminders/{r1['id']}", headers=h_a, json={"status": "completed"})
    client.post(
        "/api/reminders",
        headers=h_a,
        json={"title": f"P9 Rem Up {uid}", "reminder_date": today, "reminder_time": "18:00"},
    )

    # Seed Document, ToolActivity, and PCMetricSnapshot for User A
    now_iso = datetime.now(timezone.utc).isoformat()
    with SessionLocal() as db:
        db.add(
            Document(
                user_id=user_a_id,
                session_id="default",
                filename=f"p9_doc_{uid}.pdf",
                file_type="pdf",
                file_hash=uid,
                file_size=1024,
                summary="Summary text",
                key_points="Key points text",
                status="INDEXED",
            )
        )
        db.add(
            ToolActivity(
                user_id=user_a_id,
                timestamp=now_iso,
                session_id="default",
                source="chat",
                tool_name="ask_document",
                status="SUCCESS",
            )
        )
        db.add(
            ToolActivity(
                user_id=user_a_id,
                timestamp=now_iso,
                session_id="default",
                source="chat",
                tool_name="create_task",
                status="ERROR",
            )
        )
        db.add(
            PCMetricSnapshot(
                user_id=user_a_id,
                cpu_percent=20.0,
                ram_percent=40.0,
                disk_percent=50.0,
                network_connected=True,
            )
        )
        db.add(
            PCMetricSnapshot(
                user_id=user_a_id,
                cpu_percent=40.0,
                ram_percent=60.0,
                disk_percent=50.0,
                network_connected=True,
            )
        )
        db.commit()

    # Verify combined dashboard accuracy for User A
    dash = client.get("/api/analytics/dashboard?range=7d", headers=h_a).json()
    assert dash["productivity"]["total_tasks"] == 2
    assert dash["productivity"]["completed_tasks"] == 1
    assert dash["productivity"]["overdue_tasks"] == 1
    assert dash["productivity"]["completion_rate"] == 50.0
    assert dash["productivity"]["reminders"]["total"] == 2
    assert dash["productivity"]["reminders"]["completed"] == 1
    assert dash["ai_usage"]["total_tool_invocations"] == 2
    assert dash["ai_usage"]["successful_executions"] == 1
    assert dash["ai_usage"]["failed_executions"] == 1
    assert dash["documents"]["total_documents"] == 1
    assert dash["documents"]["summarized_documents"] == 1
    assert dash["documents"]["key_points_extracted"] == 1
    assert dash["documents"]["qa_activity"] == 1
    assert dash["pc_performance"]["monitoring_available"] is True
    assert dash["pc_performance"]["averages"]["cpu_percent"] == 30.0
    assert dash["pc_performance"]["peaks"]["cpu_percent"] == 40.0
    assert dash["pc_performance"]["averages"]["ram_percent"] == 50.0

    # Verify dedicated sub-endpoints
    assert client.get(f"/api/analytics/tasks?range=today", headers=h_a).status_code == 200
    assert client.get(f"/api/analytics/reminders?range=30d", headers=h_a).status_code == 200
    assert client.get(f"/api/analytics/ai?range=custom&start_date={today}&end_date={today}", headers=h_a).status_code == 200
    assert client.get("/api/analytics/documents", headers=h_a).status_code == 200
    assert client.get("/api/analytics/pc", headers=h_a).status_code == 200

    # Verify User B isolation
    b_dash = client.get("/api/analytics/dashboard", headers=h_b).json()
    assert b_dash["productivity"]["total_tasks"] == 0
    assert b_dash["ai_usage"]["total_tool_invocations"] == 0
    assert b_dash["documents"]["total_documents"] == 0
    assert b_dash["pc_performance"]["monitoring_available"] is False

    # Verify AI tool & Gemini unavailable deterministic fallback
    assert get_tool("get_analytics_summary") is not None
    t_res = execute_tool("get_analytics_summary", {"range_key": "7d"}, user_id=user_a_id)
    assert t_res.success is True
    assert "1/2 completed (50.0%)" in t_res.data
    assert "Avg CPU 30.0%" in t_res.data

    with patch("app.agent.agent.handle_request", side_effect=RuntimeError("Gemini offline")):
        # Test assistant deterministic fallback directly
        from app.ai.assistant import process_message

        fb = process_message("How productive was I this week?", session_id="p9-fb", user_id=user_a_id)
        assert fb["success"] is True
        assert "50.0%" in fb["message"]
