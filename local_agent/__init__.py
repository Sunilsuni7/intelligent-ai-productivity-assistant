"""Secure Local PC Agent package for Windows-first hardware telemetry and allowlisted actions."""

from local_agent.metrics import SystemMetricsCollector
from local_agent.actions import (
    ALLOWED_ACTIONS,
    CRITICAL_PROCESS_NAMES,
    execute_allowlisted_action,
    terminate_user_process,
)

__all__ = [
    "ALLOWED_ACTIONS",
    "CRITICAL_PROCESS_NAMES",
    "SystemMetricsCollector",
    "execute_allowlisted_action",
    "terminate_user_process",
]
