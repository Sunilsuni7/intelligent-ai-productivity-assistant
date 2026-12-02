from datetime import datetime, timezone

from app.database.database import get_connection


# =========================================================
# CREATE TASK
# =========================================================

def create_task(title, priority="medium", due_date=None, description=None, session_id="default", user_id=None, category="General", due_time=None):
    """
    Create a new productivity task.
    """

    connection = get_connection()
    cursor = connection.cursor()
    now_str = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute(
        """
        INSERT INTO tasks (user_id, session_id, title, description, priority, category, due_date, due_time, status, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (user_id, session_id, title, description, priority, category, due_date, due_time, "pending", now_str)
    )

    task_id = cursor.lastrowid

    connection.commit()
    connection.close()

    return task_id


def find_duplicate_task(title, session_id="default", user_id=None):
    """Return an existing pending task with the same normalized title for this user/session."""
    connection = get_connection()
    cursor = connection.cursor()
    if user_id is not None:
        cursor.execute(
            "SELECT * FROM tasks WHERE user_id = ? AND LOWER(TRIM(title)) = LOWER(TRIM(?)) AND status = 'pending'",
            (user_id, title),
        )
    else:
        cursor.execute(
            "SELECT * FROM tasks WHERE session_id = ? AND LOWER(TRIM(title)) = LOWER(TRIM(?)) AND status = 'pending'",
            (session_id, title),
        )
    row = cursor.fetchone()
    connection.close()
    return dict(row) if row else None


# =========================================================
# GET TASKS
# =========================================================

def get_tasks(session_id="default", status="pending", user_id=None):
    """
    Return tasks filtered by status and user/session.
    """

    connection = get_connection()
    cursor = connection.cursor()

    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id

    if status:
        cursor.execute(
            f"""
            SELECT * FROM tasks WHERE {owner_col} = ? AND status = ?
            ORDER BY
                CASE priority
                    WHEN 'high' THEN 1
                    WHEN 'medium' THEN 2
                    WHEN 'low' THEN 3
                    ELSE 4
                END,
                id DESC
            """,
            (owner_val, status)
        )
    else:
        cursor.execute(
            f"""
            SELECT *
            FROM tasks
            WHERE {owner_col} = ?
            ORDER BY id DESC
            """,
            (owner_val,)
        )

    rows = cursor.fetchall()

    tasks = [dict(row) for row in rows]

    connection.close()

    return tasks


def get_completed_tasks(session_id="default", user_id=None, limit=10):
    """Return recently completed tasks for this user/session."""
    connection = get_connection()
    cursor = connection.cursor()
    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id
    cursor.execute(
        f"SELECT * FROM tasks WHERE {owner_col} = ? AND status = 'completed' ORDER BY COALESCE(completed_at, created_at) DESC, id DESC LIMIT ?",
        (owner_val, limit),
    )
    rows = [dict(r) for r in cursor.fetchall()]
    connection.close()
    return rows


def get_overdue_tasks(session_id="default", user_id=None):
    """Return non-completed tasks whose due_date is before today (IST)."""
    from zoneinfo import ZoneInfo
    today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
    connection = get_connection()
    cursor = connection.cursor()
    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id
    cursor.execute(
        f"""
        SELECT * FROM tasks
        WHERE {owner_col} = ? AND status != 'completed' AND due_date IS NOT NULL AND due_date != '' AND due_date < ?
        ORDER BY due_date ASC
        """,
        (owner_val, today_str),
    )
    rows = [dict(r) for r in cursor.fetchall()]
    connection.close()
    return rows


# =========================================================
# GET SINGLE TASK
# =========================================================

def get_task(task_id, session_id="default"):
    """
    Return one task by ID for the given session.
    """

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT *
        FROM tasks
        WHERE session_id = ? AND id = ?
        """,
        (session_id, task_id)
    )

    row = cursor.fetchone()

    connection.close()

    if row:
        return dict(row)

    return None


# =========================================================
# COMPLETE TASK
# =========================================================

def complete_task(task_id, session_id="default", user_id=None):
    """
    Mark a task as completed.
    """

    connection = get_connection()
    cursor = connection.cursor()

    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id

    cursor.execute(
        f"""
        UPDATE tasks SET status = ?, completed_at = CURRENT_TIMESTAMP WHERE {owner_col} = ? AND id = ?
        """,
        (
            "completed",
            owner_val,
            task_id
        )
    )

    connection.commit()

    updated = cursor.rowcount

    connection.close()

    return updated > 0


# =========================================================
# DELETE TASK
# =========================================================

def delete_task(task_id, session_id="default", user_id=None):
    """
    Delete a task by ID.
    """

    connection = get_connection()
    cursor = connection.cursor()

    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id

    cursor.execute(
        f"""
        DELETE FROM tasks WHERE {owner_col} = ? AND id = ?
        """,
        (owner_val, task_id)
    )

    connection.commit()

    deleted = cursor.rowcount

    connection.close()

    return deleted > 0


# =========================================================
# UPDATE TASK
# =========================================================

def update_task(
    task_id,
    title=None,
    priority=None,
    due_date=None,
    due_time=None,
    description=None,
    status=None,
    session_id="default",
    user_id=None
):
    """
    Update task fields for the given user/session.
    """

    connection = get_connection()
    cursor = connection.cursor()

    updates = []
    values = []

    if title is not None:
        updates.append("title = ?")
        values.append(title)

    if priority is not None:
        updates.append("priority = ?")
        values.append(priority)

    if due_date is not None:
        updates.append("due_date = ?")
        values.append(due_date)

    if due_time is not None:
        updates.append("due_time = ?")
        values.append(due_time)

    if description is not None:
        updates.append("description = ?")
        values.append(description)

    if status is not None:
        updates.append("status = ?")
        values.append(status)
        if status == "completed":
            updates.append("completed_at = CURRENT_TIMESTAMP")

    if not updates:
        connection.close()
        return False

    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id
    values.extend([owner_val, task_id])

    query = f"""
        UPDATE tasks
        SET {", ".join(updates)}
        WHERE {owner_col} = ? AND id = ?
    """

    cursor.execute(
        query,
        values
    )

    connection.commit()

    updated = cursor.rowcount

    connection.close()

    return updated > 0


# =========================================================
# PENDING TASK COUNT
# =========================================================

def get_pending_task_count(session_id="default"):
    """
    Return number of pending tasks for the given session.
    """

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT COUNT(*) AS count
        FROM tasks
        WHERE session_id = ? AND status = ?
        """,
        (session_id, "pending")
    )

    result = cursor.fetchone()

    connection.close()

    return result["count"] if result else 0


# =========================================================
# TASK EXTRACTION HELPERS
# =========================================================

def extract_task_title(message):
    """
    Extract the task title from a natural-language request.
    """

    text = message.strip()

    patterns = [
        r"^(?:create|add|make)\s+(?:a\s+)?task\s+(?:to\s+)?(.+)$",
        r"^(?:create|add|make)\s+(?:a\s+)?task\s*:\s*(.+)$",
        r"^task\s*:\s*(.+)$",
    ]

    for pattern in patterns:

        match = __import__("re").search(
            pattern,
            text,
            __import__("re").IGNORECASE
        )

        if match:

            title = match.group(1).strip()

            title = __import__("re").sub(
                r"\b(?:high|medium|low)\s+priority\b",
                "",
                title,
                flags=__import__("re").IGNORECASE
            )

            title = __import__("re").sub(
                r"\b(?:today|tomorrow)\b",
                "",
                title,
                flags=__import__("re").IGNORECASE
            )

            return title.strip(" .,:-")

    return text


def extract_task_priority(message):
    """
    Extract task priority.
    """

    text = message.lower()

    if "high priority" in text:
        return "high"

    if "low priority" in text:
        return "low"

    if "medium priority" in text:
        return "medium"

    return "medium"


def extract_task_due_date(message):
    """
    Extract today/tomorrow due date.
    """

    text = message.lower()

    today = datetime.now().date()

    if "tomorrow" in text:

        return (
            today.replace(
                day=today.day
            )
        ).fromordinal(
            today.toordinal() + 1
        ).isoformat()

    if "today" in text:
        return today.isoformat()

    return None


def extract_task_id(message):
    """
    Extract a numeric task ID.
    """

    match = __import__("re").search(
        r"\b(?:task\s*)?#?(\d+)\b",
        message,
        __import__("re").IGNORECASE
    )

    if match:
        return int(match.group(1))

    return None
