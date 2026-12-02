import os
import subprocess
import sys
import uuid
from unittest.mock import MagicMock, patch

import psutil
from fastapi.testclient import TestClient

from app.agent.executor import execute_tool
from app.agent.tool_registry import get_tool
from app.database.database import SessionLocal
from app.main import app
from app.models.orm import PCMetricSnapshot
from local_agent.actions import execute_allowlisted_action, terminate_user_process
from local_agent.metrics import SystemMetricsCollector
from local_agent.server import LOCAL_AGENT_HOST, agent_app, get_agent_token, local_agent_manager


def _register(client: TestClient, email: str, name: str = "Phase 8 User"):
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


def test_local_agent_loopback_security_and_auth():
    assert LOCAL_AGENT_HOST == "127.0.0.1"
    agent_client = TestClient(agent_app)

    # Missing token -> 401
    assert agent_client.get("/agent/health").status_code == 401
    # Wrong token -> 401
    assert agent_client.get("/agent/metrics", headers={"X-Agent-Token": "wrong"}).status_code == 401
    # Disallowed Origin (CSRF protection) -> 403
    assert (
        agent_client.get(
            "/agent/health",
            headers={"X-Agent-Token": get_agent_token(), "Origin": "https://evil.example.com"},
        ).status_code
        == 403
    )
    # Valid token + allowed origin -> 200
    ok = agent_client.get(
        "/agent/health",
        headers={"X-Agent-Token": get_agent_token(), "Origin": "http://127.0.0.1:5173"},
    )
    assert ok.status_code == 200
    assert ok.json()["host"] == "127.0.0.1"


def test_metrics_unsupported_battery_and_process_permissions():
    with patch("local_agent.metrics.psutil.sensors_battery", return_value=None):
        m = SystemMetricsCollector.get_system_metrics()
        assert m["battery"]["available"] is False
        assert "No battery" in m["battery"]["status"]
        assert m["cpu"]["percent"] is not None
        assert m["memory"]["total_gb"] > 0
        assert m["disk"]["total_gb"] > 0
        assert m["uptime"]["seconds"] >= 0

    # Mock process_iter with AccessDenied and high-resource process
    denied_proc = MagicMock()
    type(denied_proc).info = property(lambda self: (_ for _ in ()).throw(psutil.AccessDenied(pid=999)))

    high_proc = MagicMock()
    high_proc.info = {
        "pid": 4321,
        "name": "heavy_worker.exe",
        "cpu_percent": 42.5,
        "memory_percent": 15.2,
        "memory_info": type("Mem", (), {"rss": 512 * 1024 * 1024})(),
        "status": "running",
        "create_time": 1700000000.0,
    }
    low_proc = MagicMock()
    low_proc.info = {
        "pid": 1234,
        "name": "idle_note.exe",
        "cpu_percent": 0.5,
        "memory_percent": 0.8,
        "memory_info": type("Mem", (), {"rss": 20 * 1024 * 1024})(),
        "status": "running",
        "create_time": 1700000000.0,
    }

    with patch("local_agent.metrics.psutil.process_iter", return_value=[denied_proc, low_proc, high_proc]):
        res = SystemMetricsCollector.list_processes(sort_by="memory", limit=10)
        assert res["permission_restricted_count"] == 1
        assert res["processes"][0]["name"] == "heavy_worker.exe"
        assert res["processes"][0]["high_resource"] is True
        assert res["processes"][1]["high_resource"] is False


def test_actions_allowlist_and_process_termination_guards():
    # Arbitrary shell command rejected
    for bad_action in ("run_shell", "powershell", "cmd", "exec_script", "delete_system32"):
        try:
            execute_allowlisted_action(bad_action, {"command": "whoami"})
            assert False, f"Expected ValueError for {bad_action}"
        except ValueError as exc:
            assert "not supported" in str(exc).lower()

    # Disallowed app rejected
    try:
        execute_allowlisted_action("open_app", {"app_name": "powershell"})
        assert False
    except ValueError as exc:
        assert "allowlist" in str(exc).lower()

    # Disallowed URL scheme rejected
    try:
        execute_allowlisted_action("open_url", {"url": "file:///C:/Windows/System32"})
        assert False
    except ValueError as exc:
        assert "http" in str(exc).lower()

    # Critical Windows process termination blocked
    mock_svchost = MagicMock()
    mock_svchost.name.return_value = "svchost.exe"
    with patch("local_agent.actions.psutil.Process", return_value=mock_svchost):
        try:
            terminate_user_process(500, "svchost.exe")
            assert False
        except ValueError as exc:
            assert "system-critical" in str(exc).lower()

    # PID/name mismatch blocked
    mock_other = MagicMock()
    mock_other.name.return_value = "python.exe"
    with patch("local_agent.actions.psutil.Process", return_value=mock_other):
        try:
            terminate_user_process(501, "notepad.exe")
            assert False
        except ValueError as exc:
            assert "mismatch" in str(exc).lower()


def test_phase8_api_lifecycle_isolation_and_retention():
    client = TestClient(app)
    uid = uuid.uuid4().hex[:8]
    tok_a, user_a_id = _register(client, f"p8_a_{uid}@example.com", "P8 User A")
    tok_b, _ = _register(client, f"p8_b_{uid}@example.com", "P8 User B")
    h_a = {"Authorization": f"Bearer {tok_a}"}
    h_b = {"Authorization": f"Bearer {tok_b}"}

    # Unauthenticated rejected
    assert client.get("/api/pc/status").status_code == 401
    assert client.get("/api/pc/metrics").status_code == 401

    # Disconnected returns 503 (never fake metrics)
    assert client.get("/api/pc/metrics", headers=h_a).status_code == 503

    # Connect User A
    conn_res = client.post("/api/pc/agent/connect", headers=h_a)
    assert conn_res.status_code == 200
    assert conn_res.json()["connected"] is True

    # User B remains disconnected (user isolation)
    assert client.get("/api/pc/status", headers=h_b).json()["connected"] is False
    assert client.get("/api/pc/metrics", headers=h_b).status_code == 503

    # Fetch metrics & processes for User A
    m_res = client.get("/api/pc/metrics", headers=h_a)
    assert m_res.status_code == 200
    body = m_res.json()
    assert body["metrics"]["cpu"]["percent"] is not None
    assert len(body["history"]) >= 1

    p_res = client.get("/api/pc/processes?sort_by=cpu&limit=10", headers=h_a)
    assert p_res.status_code == 200
    assert len(p_res.json()["processes"]) >= 1

    # Unconfirmed action & arbitrary shell command rejected
    assert (
        client.post(
            "/api/pc/actions/execute",
            headers=h_a,
            json={"action": "open_app", "params": {"app_name": "notepad"}, "confirm": False},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/pc/actions/execute",
            headers=h_a,
            json={"action": "shell_exec", "params": {"cmd": "dir"}, "confirm": True},
        ).status_code
        == 400
    )

    # Unconfirmed termination rejected
    assert (
        client.post(
            "/api/pc/processes/terminate",
            headers=h_a,
            json={"pid": 9999, "process_name": "notepad.exe", "confirm": False},
        ).status_code
        == 400
    )

    # History retention cap (60 per user)
    with SessionLocal() as db:
        for _ in range(65):
            db.add(PCMetricSnapshot(user_id=user_a_id, cpu_percent=10.0, ram_percent=20.0, network_connected=True))
        db.commit()
    client.get("/api/pc/metrics", headers=h_a)
    with SessionLocal() as db:
        cnt = db.query(PCMetricSnapshot).filter(PCMetricSnapshot.user_id == user_a_id).count()
        assert cnt <= 60

    # Disconnect
    disc = client.post("/api/pc/agent/disconnect", headers=h_a)
    assert disc.status_code == 200
    assert disc.json()["connected"] is False
    assert client.get("/api/pc/metrics", headers=h_a).status_code == 503


def test_phase8_ai_system_tools():
    for tname in ("get_system_status", "get_battery_status", "list_running_processes", "get_top_resource_consumers"):
        assert get_tool(tname) is not None

    st = execute_tool("get_system_status", {})
    assert st.success is True and "CPU Usage" in st.data

    top = execute_tool("get_top_resource_consumers", {"resource": "memory", "limit": 3})
    assert top.success is True and "running processes" in top.data.lower()


def test_alembic_0006_upgrade_and_downgrade(tmp_path):
    db_file = tmp_path / "alembic_p8.db"
    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_file}"

    up = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, capture_output=True, text=True)
    assert up.returncode == 0, up.stderr

    down = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade", "0005_phase7_documents"],
        env=env,
        capture_output=True,
        text=True,
    )
    assert down.returncode == 0, down.stderr

    reup = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], env=env, capture_output=True, text=True)
    assert reup.returncode == 0, reup.stderr
