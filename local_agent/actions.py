import getpass
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from typing import Any, Dict
from urllib.parse import urlparse

import psutil

ALLOWED_ACTIONS = {"open_app", "open_url", "open_folder", "refresh_metrics", "get_system_info"}

ALLOWED_APPS = {
    "notepad": ["notepad.exe"] if os.name == "nt" else ["gedit"],
    "calculator": ["calc.exe"] if os.name == "nt" else ["gnome-calculator"],
    "paint": ["mspaint.exe"] if os.name == "nt" else ["gimp"],
    "explorer": ["explorer.exe"] if os.name == "nt" else ["xdg-open", "."],
}

ALLOWED_FOLDERS = {
    "desktop": Path(os.path.expanduser("~")) / "Desktop",
    "documents": Path(os.path.expanduser("~")) / "Documents",
    "downloads": Path(os.path.expanduser("~")) / "Downloads",
}

CRITICAL_PROCESS_NAMES = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "winlogon.exe",
    "dwm.exe",
    "explorer.exe",
    "fontdrvhost.exe",
    "sihost.exe",
    "taskhostw.exe",
    "init",
    "systemd",
    "launchd",
}


def execute_allowlisted_action(action: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """Execute only explicitly allowlisted local actions with strict argument validation."""
    params = params or {}
    act = (action or "").strip().lower()
    if act not in ALLOWED_ACTIONS:
        raise ValueError(
            f"Action '{action}' is not supported. Allowed actions: {', '.join(sorted(ALLOWED_ACTIONS))}."
        )

    if act in ("refresh_metrics", "get_system_info"):
        from local_agent.metrics import SystemMetricsCollector

        return {
            "action": act,
            "success": True,
            "message": "System metrics refreshed.",
            "data": SystemMetricsCollector.get_system_metrics(),
        }

    if act == "open_app":
        app_name = str(params.get("app_name") or "").strip().lower()
        if app_name not in ALLOWED_APPS:
            raise ValueError(
                f"Application '{app_name}' is not in the approved allowlist ({', '.join(sorted(ALLOWED_APPS))})."
            )
        cmd = ALLOWED_APPS[app_name]
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {
            "action": act,
            "success": True,
            "message": f"Launched approved application '{app_name}'.",
        }

    if act == "open_url":
        url = str(params.get("url") or "").strip()
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("Only valid http:// or https:// URLs are allowed.")
        webbrowser.open(url)
        return {
            "action": act,
            "success": True,
            "message": f"Opened URL in default browser: {url}",
        }

    if act == "open_folder":
        folder_key = str(params.get("folder") or "").strip().lower()
        if folder_key not in ALLOWED_FOLDERS:
            raise ValueError(
                f"Folder '{folder_key}' is not approved. Allowed folders: {', '.join(sorted(ALLOWED_FOLDERS))}."
            )
        target = ALLOWED_FOLDERS[folder_key].resolve()
        if not target.exists():
            raise ValueError(f"Approved folder '{folder_key}' does not exist on this machine.")
        if os.name == "nt":
            os.startfile(str(target))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target)])
        return {
            "action": act,
            "success": True,
            "message": f"Opened approved folder '{folder_key}'.",
        }

    raise ValueError("Unsupported action.")


def terminate_user_process(pid: int, expected_name: str) -> Dict[str, Any]:
    """Safely terminate a user-owned, non-critical process after revalidating PID and name."""
    if not isinstance(pid, int) or pid <= 4 or pid == os.getpid():
        raise ValueError("Refusing to terminate protected or current PID.")

    try:
        proc = psutil.Process(pid)
        actual_name = (proc.name() or "").strip()
    except psutil.NoSuchProcess:
        raise ValueError(f"Process PID {pid} no longer exists.")
    except psutil.AccessDenied:
        raise ValueError(f"Permission denied inspecting PID {pid}.")

    if actual_name.lower() != (expected_name or "").strip().lower():
        raise ValueError(
            f"Process identity mismatch for PID {pid}: expected '{expected_name}', found '{actual_name}'."
        )

    if actual_name.lower() in CRITICAL_PROCESS_NAMES:
        raise ValueError(f"Refusing to terminate system-critical process '{actual_name}'.")

    # Verify user ownership when username is accessible
    try:
        proc_user = (proc.username() or "").split("\\")[-1].lower()
        current_user = getpass.getuser().lower()
        if proc_user and current_user and proc_user != current_user:
            raise ValueError("Refusing to terminate a process owned by another user.")
    except psutil.AccessDenied:
        raise ValueError("Permission denied verifying process ownership.")

    proc.terminate()
    return {
        "success": True,
        "pid": pid,
        "process_name": actual_name,
        "message": f"Sent termination signal to '{actual_name}' (PID {pid}).",
    }
