import logging
import pytest
from app.ai.assistant import save_chat_history, get_chat_history, process_message
from app.database.database import create_tables, get_connection
from app.tasks.task_manager import (
    create_task,
    get_tasks,
    get_task,
    update_task,
    get_pending_task_count,
)
from app.reminders.reminder_manager import create_reminder, get_reminders, get_reminder
from app.reminders import scheduler
from app.memory.memory_manager import add_memory, list_memories, deactivate_memory
from app.agent.tools import list_memories_tool

@pytest.fixture(autouse=True)
def setup_teardown():
    create_tables()
    conn = get_connection()
    c = conn.cursor()
    c.execute("DELETE FROM chat_history")
    c.execute("DELETE FROM tasks")
    c.execute("DELETE FROM reminders")
    c.execute("DELETE FROM memories")
    conn.commit()
    conn.close()
    scheduler._notified_reminders.clear()
    yield

def test_session_isolation():
    # Session A writes private data
    save_chat_history(session_id="session_A", user_message="My secret is 123", assistant_response="Got it.")
    
    # Session B writes other data
    save_chat_history(session_id="session_B", user_message="What is my secret?", assistant_response="I don't know.")
    
    # Session A reads
    hist_A = get_chat_history("session_A", limit=5)
    assert len(hist_A) == 1
    assert "123" in hist_A[0]["user_message"]
    
    # Session B reads
    hist_B = get_chat_history("session_B", limit=5)
    assert len(hist_B) == 1
    assert "123" not in hist_B[0]["user_message"]
    assert "I don't know" in hist_B[0]["assistant_response"]
    
    # This verifies strict isolation on the backend.


def test_task_session_isolation():
    task_a = create_task(title="Secret A task", priority="high", session_id="session_A")
    create_task(title="Public B task", priority="low", session_id="session_B")

    # status=None must still filter by session_id
    tasks_a = get_tasks(session_id="session_A", status=None)
    tasks_b = get_tasks(session_id="session_B", status=None)
    assert [t["title"] for t in tasks_a] == ["Secret A task"]
    assert [t["title"] for t in tasks_b] == ["Public B task"]

    # get_task must enforce session ownership
    assert get_task(task_a, session_id="session_A")["title"] == "Secret A task"
    assert get_task(task_a, session_id="session_B") is None

    # update_task must enforce session ownership
    assert update_task(task_a, title="Tampered", session_id="session_B") is False
    assert get_task(task_a, session_id="session_A")["title"] == "Secret A task"

    # pending count must be scoped by session_id
    assert get_pending_task_count(session_id="session_A") == 1
    assert get_pending_task_count(session_id="session_B") == 1


def test_reminder_session_isolation_and_scheduler(caplog):
    rem_a = create_reminder("session_A", "Call Alice", "2020-01-01", "09:00")
    rem_b = create_reminder("session_B", "Call Bob", "2020-01-01", "09:00")

    assert get_reminder(rem_a, session_id="session_A")["title"] == "Call Alice"
    assert get_reminder(rem_a, session_id="session_B") is None
    assert len(get_reminders(session_id="session_A", status="pending")) == 1

    with caplog.at_level(logging.INFO):
        scheduler.check_reminders()

    assert ("session_A", rem_a) in scheduler._notified_reminders
    assert ("session_B", rem_b) in scheduler._notified_reminders
    assert "Call Alice" in caplog.text
    assert "Call Bob" in caplog.text


def test_memory_session_isolation():
    add_memory(session_id="session_A", content="User A prefers dark mode")
    add_memory(session_id="session_B", content="User B prefers light mode")

    mems_a = list_memories(session_id="session_A")
    mems_b = list_memories(session_id="session_B")
    assert len(mems_a) == 1 and mems_a[0]["content"] == "User A prefers dark mode"
    assert len(mems_b) == 1 and mems_b[0]["content"] == "User B prefers light mode"

    # Session B cannot deactivate Session A's memory
    res = deactivate_memory(session_id="session_B", content_query="dark mode")
    assert res["success"] is False
    assert len(list_memories(session_id="session_A")) == 1

    # Tool wrapper respects session_id
    tool_out = list_memories_tool(session_id="session_B")
    assert "light mode" in tool_out
    assert "dark mode" not in tool_out


def test_fallback_unknown_command_without_gemini_client(monkeypatch):
    monkeypatch.setattr("app.ai.assistant.client", None)
    res = process_message("Do a backflip", session_id="session_A")
    assert res["success"] is False
