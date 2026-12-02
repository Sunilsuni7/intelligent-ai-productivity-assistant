import os
import secrets
import threading
import time
from typing import Any, Dict, Optional

import httpx
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from local_agent.actions import execute_allowlisted_action, terminate_user_process
from local_agent.metrics import SystemMetricsCollector

LOCAL_AGENT_HOST = "127.0.0.1"  # Never bind to 0.0.0.0
LOCAL_AGENT_PORT = int(os.getenv("LOCAL_AGENT_PORT", "8765"))
ALLOWED_AGENT_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
}

_RUNTIME_AGENT_TOKEN = os.getenv("LOCAL_AGENT_TOKEN") or secrets.token_urlsafe(32)


def get_agent_token() -> str:
    return _RUNTIME_AGENT_TOKEN


def verify_agent_request(
    request: Request,
    x_agent_token: Optional[str] = Header(default=None, alias="X-Agent-Token"),
) -> None:
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") not in ALLOWED_AGENT_ORIGINS:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Origin not allowed for local PC agent.",
        )
    expected = get_agent_token()
    if not x_agent_token or not secrets.compare_digest(x_agent_token, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing local agent pairing token.",
        )


class ActionExecutePayload(BaseModel):
    action: str = Field(..., min_length=1)
    params: Dict[str, Any] = Field(default_factory=dict)


class ProcessTerminatePayload(BaseModel):
    pid: int = Field(..., gt=4)
    process_name: str = Field(..., min_length=1)
    confirm: bool = False


agent_app = FastAPI(title="AssistantOS Local PC Agent", version="1.0.0")
agent_app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(ALLOWED_AGENT_ORIGINS),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["X-Agent-Token", "Content-Type"],
)


@agent_app.get("/agent/health")
def agent_health(_: None = Depends(verify_agent_request)):
    return {
        "status": "connected",
        "host": LOCAL_AGENT_HOST,
        "port": LOCAL_AGENT_PORT,
    }


@agent_app.get("/agent/metrics")
def agent_metrics(_: None = Depends(verify_agent_request)):
    return SystemMetricsCollector.get_system_metrics()


@agent_app.get("/agent/processes")
def agent_processes(
    search: str = "",
    sort_by: str = "cpu",
    limit: int = 50,
    _: None = Depends(verify_agent_request),
):
    return SystemMetricsCollector.list_processes(search=search, sort_by=sort_by, limit=limit)


@agent_app.post("/agent/actions")
def agent_execute_action(
    payload: ActionExecutePayload,
    _: None = Depends(verify_agent_request),
):
    try:
        return execute_allowlisted_action(payload.action, payload.params)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@agent_app.post("/agent/processes/terminate")
def agent_terminate_process(
    payload: ProcessTerminatePayload,
    _: None = Depends(verify_agent_request),
):
    if not payload.confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit confirmation is required before terminating a process.",
        )
    try:
        return terminate_user_process(payload.pid, payload.process_name)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


class LocalAgentManager:
    """Manages loopback-only pairing and lifecycle for the local PC agent."""

    def __init__(self) -> None:
        self._server: Optional[uvicorn.Server] = None
        self._thread: Optional[threading.Thread] = None
        self._connected_users: set[int] = set()
        self._last_updated: Optional[str] = None
        self._last_error: Optional[str] = None
        self._lock = threading.Lock()

    @property
    def base_url(self) -> str:
        return f"http://{LOCAL_AGENT_HOST}:{LOCAL_AGENT_PORT}"

    def _ensure_daemon_running(self) -> None:
        # Check if loopback agent is already responding
        try:
            resp = httpx.get(
                f"{self.base_url}/agent/health",
                headers={"X-Agent-Token": get_agent_token()},
                timeout=1.5,
            )
            if resp.status_code == 200:
                return
        except Exception:
            pass

        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            config = uvicorn.Config(
                agent_app,
                host=LOCAL_AGENT_HOST,
                port=LOCAL_AGENT_PORT,
                log_level="warning",
            )
            self._server = uvicorn.Server(config)
            self._thread = threading.Thread(target=self._server.run, daemon=True)
            self._thread.start()

        for _ in range(20):
            try:
                resp = httpx.get(
                    f"{self.base_url}/agent/health",
                    headers={"X-Agent-Token": get_agent_token()},
                    timeout=1.0,
                )
                if resp.status_code == 200:
                    return
            except Exception:
                time.sleep(0.15)
        raise RuntimeError("Local PC agent failed to start on 127.0.0.1.")

    def connect(self, user_id: int) -> Dict[str, Any]:
        self._ensure_daemon_running()
        with self._lock:
            self._connected_users.add(user_id)
            self._last_error = None
        return self.status(user_id)

    def disconnect(self, user_id: int) -> Dict[str, Any]:
        with self._lock:
            self._connected_users.discard(user_id)
            if not self._connected_users and self._server is not None:
                self._server.should_exit = True
                self._server = None
                self._thread = None
        return self.status(user_id)

    def is_connected(self, user_id: int) -> bool:
        return user_id in self._connected_users

    def status(self, user_id: int) -> Dict[str, Any]:
        connected = self.is_connected(user_id)
        daemon_alive = False
        if connected:
            try:
                resp = httpx.get(
                    f"{self.base_url}/agent/health",
                    headers={"X-Agent-Token": get_agent_token()},
                    timeout=2.0,
                )
                daemon_alive = resp.status_code == 200
                if not daemon_alive:
                    self._last_error = f"Agent returned HTTP {resp.status_code}"
            except Exception as exc:
                self._last_error = str(exc)
                connected = False

        state = "connected" if (connected and daemon_alive) else ("error" if self._last_error and connected else "disconnected")
        return {
            "state": state,
            "connected": state == "connected",
            "host": LOCAL_AGENT_HOST,
            "port": LOCAL_AGENT_PORT,
            "last_updated": self._last_updated,
            "error": self._last_error if state != "connected" else None,
        }

    def fetch_metrics(self, user_id: int) -> Dict[str, Any]:
        if not self.is_connected(user_id):
            raise RuntimeError("Local PC agent is disconnected.")
        resp = httpx.get(
            f"{self.base_url}/agent/metrics",
            headers={"X-Agent-Token": get_agent_token()},
            timeout=5.0,
        )
        resp.raise_for_status()
        data = resp.json()
        self._last_updated = data.get("collected_at")
        self._last_error = None
        return data

    def fetch_processes(self, user_id: int, search: str = "", sort_by: str = "cpu", limit: int = 50) -> Dict[str, Any]:
        if not self.is_connected(user_id):
            raise RuntimeError("Local PC agent is disconnected.")
        resp = httpx.get(
            f"{self.base_url}/agent/processes",
            params={"search": search, "sort_by": sort_by, "limit": limit},
            headers={"X-Agent-Token": get_agent_token()},
            timeout=5.0,
        )
        resp.raise_for_status()
        data = resp.json()
        self._last_updated = data.get("collected_at")
        self._last_error = None
        return data

    def execute_action(self, user_id: int, action: str, params: Dict[str, Any]) -> Dict[str, Any]:
        if not self.is_connected(user_id):
            raise RuntimeError("Local PC agent is disconnected.")
        resp = httpx.post(
            f"{self.base_url}/agent/actions",
            json={"action": action, "params": params},
            headers={"X-Agent-Token": get_agent_token()},
            timeout=5.0,
        )
        if resp.status_code >= 400:
            detail = resp.json().get("detail", "Action failed")
            raise ValueError(detail)
        return resp.json()

    def terminate_process(self, user_id: int, pid: int, process_name: str, confirm: bool) -> Dict[str, Any]:
        if not self.is_connected(user_id):
            raise RuntimeError("Local PC agent is disconnected.")
        resp = httpx.post(
            f"{self.base_url}/agent/processes/terminate",
            json={"pid": pid, "process_name": process_name, "confirm": confirm},
            headers={"X-Agent-Token": get_agent_token()},
            timeout=5.0,
        )
        if resp.status_code >= 400:
            detail = resp.json().get("detail", "Process termination failed")
            raise ValueError(detail)
        return resp.json()


local_agent_manager = LocalAgentManager()


if __name__ == "__main__":
    uvicorn.run(agent_app, host=LOCAL_AGENT_HOST, port=LOCAL_AGENT_PORT)
