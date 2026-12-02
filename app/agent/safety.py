import json
from enum import Enum
from typing import Any, Dict, Optional
from app.database.database import get_connection


class RiskLevel(str, Enum):
    READ = "READ"
    WRITE = "WRITE"
    DESTRUCTIVE = "DESTRUCTIVE"
    EXTERNAL = "EXTERNAL"


def _ensure_pending_table(cursor):
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS pending_confirmations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            session_id TEXT UNIQUE NOT NULL,
            tool_name TEXT NOT NULL,
            arguments_json TEXT NOT NULL,
            prompt TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)


def set_pending_action(
    session_id: str,
    tool_name: str,
    arguments: Dict[str, Any],
    prompt: str,
    user_id: Optional[int] = None,
):
    conn = get_connection()
    try:
        cursor = conn.cursor()
        _ensure_pending_table(cursor)
        cursor.execute("DELETE FROM pending_confirmations WHERE session_id = ?", (session_id,))
        cursor.execute(
            """
            INSERT INTO pending_confirmations (user_id, session_id, tool_name, arguments_json, prompt, created_at)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """,
            (user_id, session_id, tool_name, json.dumps(arguments or {}), prompt),
        )
        conn.commit()
    finally:
        conn.close()


def get_pending_action(session_id: str) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    cursor = conn.cursor()
    _ensure_pending_table(cursor)
    cursor.execute(
        "SELECT user_id, tool_name, arguments_json, prompt FROM pending_confirmations WHERE session_id = ?",
        (session_id,),
    )
    row = cursor.fetchone()
    conn.close()
    if not row:
        return None
    return {
        "user_id": row["user_id"],
        "tool_name": row["tool_name"],
        "arguments": json.loads(row["arguments_json"]),
        "prompt": row["prompt"],
    }


def clear_pending_action(session_id: str):
    conn = get_connection()
    cursor = conn.cursor()
    _ensure_pending_table(cursor)
    cursor.execute("DELETE FROM pending_confirmations WHERE session_id = ?", (session_id,))
    conn.commit()
    conn.close()
