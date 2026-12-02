import os
import subprocess
import sys
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.main import app


def _register(client: TestClient, email: str, name: str = "Desktop Notif User"):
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


def test_due_reminders_delivery_dedupe_recurring_and_isolation():
    client = TestClient(app)
    assert client.get("/api/reminders/due").status_code == 401

    uid = uuid.uuid4().hex[:8]
    tok_a, _ = _register(client, f"dn_a_{uid}@example.com", "DN User A")
    tok_b, _ = _register(client, f"dn_b_{uid}@example.com", "DN User B")
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
    today_str = now_ist.strftime("%Y-%m-%d")
    yesterday_str = (now_ist.date() - timedelta(days=1)).isoformat()
    tomorrow_str = (now_ist.date() + timedelta(days=1)).isoformat()

    # 1. Future reminder (tomorrow) -> NOT due
    client.post(
        "/api/reminders",
        headers=h_a,
        json={"title": f"Future {uid}", "reminder_date": tomorrow_str, "reminder_time": "09:00"},
    )

    # 2. Completed reminder -> NOT due
    r_done = client.post(
        "/api/reminders",
        headers=h_a,
        json={"title": f"Completed {uid}", "reminder_date": yesterday_str, "reminder_time": "09:00"},
    ).json()
    client.put(f"/api/reminders/{r_done['id']}", headers=h_a, json={"status": "completed"})

    # 3. Due recurring daily reminder (yesterday at 00:01 -> guaranteed <= now)
    r_due = client.post(
        "/api/reminders",
        headers=h_a,
        json={
            "title": f"Food {uid}",
            "reminder_date": yesterday_str,
            "reminder_time": "00:01",
            "recurrence": "daily",
        },
    ).json()

    # Poll due reminders -> returns Food
    due_res = client.get("/api/reminders/due", headers=h_a)
    assert due_res.status_code == 200
    due_list = due_res.json()["due_reminders"]
    assert len(due_list) == 1
    item = due_list[0]
    assert item["id"] == r_due["id"]
    assert item["title"] == f"Food {uid}"
    assert item["occurrence_key"] == f"reminder_due:{r_due['id']}:{yesterday_str}:00:01"

    # Cross-user isolation: User B sees nothing and cannot mark User A's notification delivered
    assert client.get("/api/reminders/due", headers=h_b).json()["due_reminders"] == []
    assert (
        client.post(f"/api/notifications/{item['notification_id']}/desktop-delivered", headers=h_b).status_code
        == 404
    )

    # Mark desktop-delivered -> subsequent polls (refresh / multi-tab) return empty
    mark_res = client.post(
        f"/api/notifications/{item['notification_id']}/desktop-delivered",
        headers=h_a,
    )
    assert mark_res.status_code == 200
    assert mark_res.json()["desktop_delivered"] is True
    assert client.get("/api/reminders/due", headers=h_a).json()["due_reminders"] == []

    # Complete recurring reminder -> creates next occurrence (today at 00:01 -> also due!)
    # and notifies separately with a distinct occurrence_key
    comp_res = client.put(f"/api/reminders/{r_due['id']}", headers=h_a, json={"status": "completed"})
    assert comp_res.status_code == 200

    next_due = client.get("/api/reminders/due", headers=h_a).json()["due_reminders"]
    assert len(next_due) == 1
    assert next_due[0]["title"] == f"Food {uid}"
    assert next_due[0]["reminder_date"] == today_str
    assert next_due[0]["occurrence_key"] != item["occurrence_key"]


def test_alembic_0007_upgrade_and_downgrade(tmp_path):
    db_file = tmp_path / "alembic_dn.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_file}"

    up = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, capture_output=True, text=True)
    assert up.returncode == 0, up.stderr

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "0006_phase8_pc_monitoring"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert down.returncode == 0, down.stderr

    reup = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, capture_output=True, text=True)
    assert reup.returncode == 0, reup.stderr
