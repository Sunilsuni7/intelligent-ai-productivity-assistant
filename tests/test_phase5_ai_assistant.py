import json
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database.database import get_db, create_tables, get_connection
from app.models.orm import Base


@pytest.fixture
def phase5_client(tmp_path, monkeypatch):
    db_file = tmp_path / "phase5_test.db"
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


def _register_and_headers(client, email: str, session_id: str = "default"):
    r = client.post(
        "/api/auth/register",
        json={
            "full_name": email.split("@")[0],
            "email": email,
            "password": "StrongPass1!",
            "confirm_password": "StrongPass1!",
        },
    )
    token = r.json()["access_token"]
    return {"Authorization": f"Bearer {token}", "X-Session-Id": session_id}


def test_unauthorized_chat_rejected(phase5_client):
    res = phase5_client.post("/api/chat", json={"message": "Hi", "session_id": "default"})
    assert res.status_code == 401


def test_context_aware_followup_and_history_isolation(phase5_client):
    h_a = _register_and_headers(phase5_client, "ctx_a@example.com", "s1")
    h_b = _register_and_headers(phase5_client, "ctx_b@example.com", "s1")

    captured_prompts = []

    def fake_gemini(prompt: str):
        captured_prompts.append(prompt)
        return json.dumps({"classification": "CONVERSATION", "plans": [], "response": "Noted, Alice."}), None

    with patch("app.agent.agent.generate_gemini_response", side_effect=fake_gemini):
        r1 = phase5_client.post("/api/chat", json={"message": "My project is Apollo", "session_id": "s1"}, headers=h_a)
        assert r1.status_code == 200

        # Follow-up should see User A's prior message in prompt history
        r2 = phase5_client.post("/api/chat", json={"message": "What is my project?", "session_id": "s1"}, headers=h_a)
        assert r2.status_code == 200
        assert "My project is Apollo" in captured_prompts[-1]

        # User B's history must NOT contain User A's messages
        r3 = phase5_client.post("/api/chat", json={"message": "What is my project?", "session_id": "s1"}, headers=h_b)
        assert r3.status_code == 200
        assert "My project is Apollo" not in captured_prompts[-1]

    hist_a = phase5_client.get("/api/chat/history?session_id=s1", headers=h_a).json()
    hist_b = phase5_client.get("/api/chat/history?session_id=s1", headers=h_b).json()
    assert len(hist_a) == 2
    assert len(hist_b) == 1


def test_nl_task_creation_duplicate_prevention_and_completed_listing(phase5_client):
    h_a = _register_and_headers(phase5_client, "nl_task@example.com", "default")
    h_b = _register_and_headers(phase5_client, "nl_task_other@example.com", "default")

    create_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{
            "type": "tool",
            "tool_name": "create_task",
            "arguments": {"title": "Submit report", "priority": "high", "due_date": "2026-12-03"},
        }],
        "response": "",
    })

    with patch("app.agent.agent.generate_gemini_response", return_value=(create_plan, None)):
        res1 = phase5_client.post("/api/chat", json={"message": "Create a high priority task to submit report tomorrow"}, headers=h_a)
        assert res1.status_code == 200
        assert res1.json()["success"] is True
        assert res1.json()["data"]["task_id"]

        # Duplicate request must NOT create a second task
        res2 = phase5_client.post("/api/chat", json={"message": "Create a high priority task to submit report tomorrow"}, headers=h_a)
        assert res2.status_code == 200
        assert res2.json()["data"]["duplicate"] is True

    tasks_a = phase5_client.get("/api/tasks", headers=h_a).json()
    tasks_b = phase5_client.get("/api/tasks", headers=h_b).json()
    assert len(tasks_a) == 1
    assert len(tasks_b) == 0

    # Complete task and verify list_completed_tasks
    tid = tasks_a[0]["id"]
    phase5_client.put(f"/api/tasks/{tid}", json={"status": "completed"}, headers=h_a)
    comp_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{"type": "tool", "tool_name": "list_completed_tasks", "arguments": {"limit": 5}}],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(comp_plan, None)):
        res_comp = phase5_client.post("/api/chat", json={"message": "Find my recently completed tasks"}, headers=h_a)
        assert res_comp.status_code == 200
        assert "Submit report" in res_comp.json()["message"]


def test_nl_reminder_validation_and_duplicate_prevention(phase5_client):
    h_a = _register_and_headers(phase5_client, "nl_rem@example.com", "default")

    bad_date_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{
            "type": "tool",
            "tool_name": "create_reminder",
            "arguments": {"title": "Meeting", "reminder_date": "2026-02-30", "reminder_time": "10:00"},
        }],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(bad_date_plan, None)):
        bad_res = phase5_client.post("/api/chat", json={"message": "Remind me on Feb 30"}, headers=h_a)
        assert bad_res.status_code == 200
        assert bad_res.json()["success"] is False
        assert "Invalid date" in bad_res.json()["message"]

    good_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{
            "type": "tool",
            "tool_name": "create_reminder",
            "arguments": {"title": "Attend meeting", "reminder_date": "2026-12-03", "reminder_time": "10:00"},
        }],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(good_plan, None)):
        ok1 = phase5_client.post("/api/chat", json={"message": "Remind me to attend a meeting at 10 AM"}, headers=h_a)
        assert ok1.json()["success"] is True
        ok2 = phase5_client.post("/api/chat", json={"message": "Remind me to attend a meeting at 10 AM"}, headers=h_a)
        assert ok2.json()["data"]["duplicate"] is True

    assert len(phase5_client.get("/api/reminders", headers=h_a).json()) == 1


def test_confirmation_workflow_and_cross_user_tool_protection(phase5_client):
    h_a = _register_and_headers(phase5_client, "conf_a@example.com", "default")
    h_b = _register_and_headers(phase5_client, "conf_b@example.com", "default")

    t_a = phase5_client.post("/api/tasks", json={"title": "Protected Task", "priority": "medium"}, headers=h_a).json()

    del_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{"type": "tool", "tool_name": "delete_task", "arguments": {"task_id": t_a["id"]}}],
        "response": "",
    })

    # User B tries to delete User A's task -> confirmation required, then fails ownership on confirm
    with patch("app.agent.agent.generate_gemini_response", return_value=(del_plan, None)):
        step1 = phase5_client.post("/api/chat", json={"message": f"Delete task {t_a['id']}"}, headers=h_b)
        assert step1.json()["status"] == "PENDING_CONFIRMATION"

    confirm_b = phase5_client.post("/api/chat", json={"message": "yes"}, headers=h_b)
    assert confirm_b.json()["success"] is False
    assert len(phase5_client.get("/api/tasks", headers=h_a).json()) == 1

    # User A deletes own task with confirmation
    with patch("app.agent.agent.generate_gemini_response", return_value=(del_plan, None)):
        step_a = phase5_client.post("/api/chat", json={"message": f"Delete task {t_a['id']}"}, headers=h_a)
        assert step_a.json()["status"] == "PENDING_CONFIRMATION"

    confirm_a = phase5_client.post("/api/chat", json={"message": "yes"}, headers=h_a)
    assert confirm_a.json()["success"] is True
    assert len(phase5_client.get("/api/tasks", headers=h_a).json()) == 0


def test_memory_tools_isolation_and_secret_rejection(phase5_client):
    h_a = _register_and_headers(phase5_client, "mem_tool_a@example.com", "default")
    h_b = _register_and_headers(phase5_client, "mem_tool_b@example.com", "default")

    rem_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{
            "type": "tool",
            "tool_name": "remember_information",
            "arguments": {"content": "I prefer Python over Java", "category": "preference", "importance": "high"},
        }],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(rem_plan, None)):
        r = phase5_client.post("/api/chat", json={"message": "Remember I prefer Python over Java"}, headers=h_a)
        assert r.json()["success"] is True

    assert len(phase5_client.get("/api/memory", headers=h_a).json()) == 1
    assert len(phase5_client.get("/api/memory", headers=h_b).json()) == 0

    # Secret rejection via tool
    secret_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{
            "type": "tool",
            "tool_name": "remember_information",
            "arguments": {"content": "my api_key=sk-secret123", "category": "context"},
        }],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(secret_plan, None)):
        sec_res = phase5_client.post("/api/chat", json={"message": "Remember api_key=sk-secret123"}, headers=h_a)
        assert "Refused" in sec_res.json()["message"]

    assert len(phase5_client.get("/api/memory", headers=h_a).json()) == 1


def test_gemini_failure_fallback_in_authenticated_chat(phase5_client):
    h_a = _register_and_headers(phase5_client, "fb_user@example.com", "default")
    with patch("app.agent.agent.generate_gemini_response", return_value=(None, "503 UNAVAILABLE")), \
         patch("app.ai.assistant.execute_tool") as mock_exec:
        from app.agent.models import ToolResult
        mock_exec.return_value = ToolResult(success=True, tool_name="open_website", message="Opened", data={})
        res = phase5_client.post("/api/chat", json={"message": "Open YouTube"}, headers=h_a)
        assert res.status_code == 200
        assert res.json()["success"] is True
        assert res.json()["fallback"] is True


def test_followup_priority_update_and_reference_resolution(phase5_client):
    h_a = _register_and_headers(phase5_client, "prio_a@example.com", "s-prio")

    create_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{
            "type": "tool",
            "tool_name": "create_task",
            "arguments": {"title": "Prepare project report", "priority": "medium", "due_date": "2026-12-03"},
        }],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(create_plan, None)):
        r1 = phase5_client.post("/api/chat", json={"message": "Create a task to prepare project report tomorrow", "session_id": "s-prio"}, headers=h_a)
        assert r1.status_code == 200
        tid = r1.json()["data"]["task_id"]

    seen_prompts = []

    def update_gemini(prompt: str):
        seen_prompts.append(prompt)
        return json.dumps({
            "classification": "TOOL ACTION",
            "plans": [{"type": "tool", "tool_name": "update_task", "arguments": {"task_id": tid, "priority": "high"}}],
            "response": "",
        }), None

    with patch("app.agent.agent.generate_gemini_response", side_effect=update_gemini):
        r2 = phase5_client.post("/api/chat", json={"message": "Make its priority high.", "session_id": "s-prio"}, headers=h_a)
        assert r2.status_code == 200
        assert r2.json()["success"] is True
        assert r2.json()["tool"] == "update_task"
        assert "high" in r2.json()["message"].lower()

    assert f"ID #{tid}" in seen_prompts[0]
    tasks = phase5_client.get("/api/tasks", headers=h_a).json()
    assert len(tasks) == 1
    assert tasks[0]["priority"] == "high"


def test_ambiguous_task_reference_asks_clarification(phase5_client):
    h_a = _register_and_headers(phase5_client, "ambig_a@example.com", "s-ambig")
    phase5_client.post("/api/tasks", json={"title": "Task Alpha", "priority": "low", "session_id": "s-ambig"}, headers=h_a)
    phase5_client.post("/api/tasks", json={"title": "Task Beta", "priority": "low", "session_id": "s-ambig"}, headers=h_a)

    ambig_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{"type": "tool", "tool_name": "update_task", "arguments": {"priority": "high"}}],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(ambig_plan, None)):
        res = phase5_client.post("/api/chat", json={"message": "Make its priority high.", "session_id": "s-ambig"}, headers=h_a)
        assert res.status_code == 200
        assert "multiple pending tasks" in res.json()["message"].lower()

    # Neither task should have been mutated
    tasks = phase5_client.get("/api/tasks", headers=h_a).json()
    assert all(t["priority"] == "low" for t in tasks)


def test_cross_user_task_update_and_invalid_priority_rejected(phase5_client):
    h_a = _register_and_headers(phase5_client, "upd_a@example.com", "default")
    h_b = _register_and_headers(phase5_client, "upd_b@example.com", "default")

    t_a = phase5_client.post("/api/tasks", json={"title": "User A Task", "priority": "low"}, headers=h_a).json()

    # Cross-user update via update_task tool rejected
    cross_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{"type": "tool", "tool_name": "update_task", "arguments": {"task_id": t_a["id"], "priority": "high"}}],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(cross_plan, None)):
        res_b = phase5_client.post("/api/chat", json={"message": f"Update task {t_a['id']} to high"}, headers=h_b)
        assert res_b.json()["success"] is False

    assert phase5_client.get("/api/tasks", headers=h_a).json()[0]["priority"] == "low"

    # Invalid priority rejected by JSONSchema
    bad_prio_plan = json.dumps({
        "classification": "TOOL ACTION",
        "plans": [{"type": "tool", "tool_name": "update_task", "arguments": {"task_id": t_a["id"], "priority": "urgent"}}],
        "response": "",
    })
    with patch("app.agent.agent.generate_gemini_response", return_value=(bad_prio_plan, None)):
        res_bad = phase5_client.post("/api/chat", json={"message": "Make it urgent"}, headers=h_a)
        assert res_bad.json()["success"] is False
    assert phase5_client.get("/api/tasks", headers=h_a).json()[0]["priority"] == "low"
