import calendar
import re
from datetime import datetime, timedelta, timezone

from app.database.database import get_connection


def advance_recurring_date(date_str: str, recurrence: str, interval_days: int = None) -> str:
    """Compute the next occurrence date (YYYY-MM-DD) for a recurring reminder."""
    base = datetime.strptime(date_str, "%Y-%m-%d").date()
    if recurrence == "daily":
        return (base + timedelta(days=1)).isoformat()
    if recurrence == "weekly":
        return (base + timedelta(weeks=1)).isoformat()
    if recurrence == "monthly":
        month = base.month + 1
        year = base.year
        if month > 12:
            month = 1
            year += 1
        last_day = calendar.monthrange(year, month)[1]
        return base.replace(year=year, month=month, day=min(base.day, last_day)).isoformat()
    if recurrence == "custom":
        days = max(1, int(interval_days or 1))
        return (base + timedelta(days=days)).isoformat()
    return date_str


# =========================================================
# CREATE REMINDER
# =========================================================

def create_reminder(session_id, 
    title,
    reminder_date,
    reminder_time,
    user_id=None,
    recurrence="none",
    recurrence_interval_days=None
):
    connection = get_connection()
    cursor = connection.cursor()
    now_str = datetime.now(timezone.utc).replace(tzinfo=None).strftime("%Y-%m-%d %H:%M:%S")

    cursor.execute(
        """
        INSERT INTO reminders (
            user_id,
            session_id,
            title,
            reminder_date,
            reminder_time,
            recurrence,
            recurrence_interval_days,
            status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            user_id,
            session_id,
            title,
            reminder_date,
            reminder_time,
            recurrence or "none",
            recurrence_interval_days,
            "pending",
            now_str
        )
    )

    connection.commit()

    reminder_id = cursor.lastrowid

    connection.close()

    return reminder_id


def find_duplicate_reminder(title, reminder_date, reminder_time, session_id="default", user_id=None):
    """Return an existing pending reminder with identical title, date, and time."""
    connection = get_connection()
    cursor = connection.cursor()
    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id
    cursor.execute(
        f"""
        SELECT * FROM reminders
        WHERE {owner_col} = ? AND LOWER(TRIM(title)) = LOWER(TRIM(?))
          AND reminder_date = ? AND reminder_time = ? AND status = 'pending'
        """,
        (owner_val, title, reminder_date, reminder_time),
    )
    row = cursor.fetchone()
    connection.close()
    return dict(row) if row else None


# =========================================================
# GET REMINDERS
# =========================================================

def get_reminders(session_id="default", status=None, user_id=None):

    connection = get_connection()
    cursor = connection.cursor()

    if user_id is not None:
        if status:
            cursor.execute(
                """
                SELECT *
                FROM reminders
                WHERE user_id = ? AND status = ?
                ORDER BY reminder_date, reminder_time
                """,
                (user_id, status)
            )
        else:
            cursor.execute(
                """
                SELECT *
                FROM reminders
                WHERE user_id = ?
                ORDER BY reminder_date, reminder_time
                """,
                (user_id,)
            )
    elif session_id is None:
        if status:
            cursor.execute(
                """
                SELECT *
                FROM reminders
                WHERE status = ?
                ORDER BY reminder_date, reminder_time
                """,
                (status,)
            )
        else:
            cursor.execute(
                """
                SELECT *
                FROM reminders
                ORDER BY reminder_date, reminder_time
                """
            )
    elif status:

        cursor.execute(
            """
            SELECT *
            FROM reminders
            WHERE session_id = ? AND status = ?
            ORDER BY reminder_date, reminder_time
            """,
            (session_id, status)
        )

    else:

        cursor.execute(
            """
            SELECT *
            FROM reminders
            WHERE session_id = ?
            ORDER BY reminder_date, reminder_time
            """,
            (session_id,)
        )

    reminders = cursor.fetchall()

    connection.close()

    return reminders


# =========================================================
# GET SINGLE REMINDER
# =========================================================

def get_reminder(reminder_id, session_id="default"):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT *
        FROM reminders
        WHERE session_id = ? AND id = ?
        """,
        (session_id, reminder_id)
    )

    reminder = cursor.fetchone()

    connection.close()

    return reminder


# =========================================================
# COMPLETE REMINDER
# =========================================================

def complete_reminder(reminder_id, session_id="default", user_id=None):

    connection = get_connection()
    cursor = connection.cursor()

    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id

    cursor.execute(
        f"""
        UPDATE reminders SET status = 'completed' WHERE {owner_col} = ? AND id = ?
        """,
        (owner_val, reminder_id)
    )

    connection.commit()

    updated = cursor.rowcount

    connection.close()

    return updated > 0


# =========================================================
# DELETE REMINDER
# =========================================================

def delete_reminder(reminder_id, session_id="default", user_id=None):

    connection = get_connection()
    cursor = connection.cursor()

    owner_col = "user_id" if user_id is not None else "session_id"
    owner_val = user_id if user_id is not None else session_id

    cursor.execute(
        f"""
        DELETE FROM reminders WHERE {owner_col} = ? AND id = ?
        """,
        (owner_val, reminder_id)
    )

    connection.commit()

    deleted = cursor.rowcount

    connection.close()

    return deleted > 0


# =========================================================
# EXTRACT REMINDER TITLE
# =========================================================

def extract_reminder_title(message):
    """
    Extract the reminder title from a user message.

    Examples:
        remind me to finish my project
        create reminder to submit resume tomorrow
        remind me to study at 6 PM
    """

    text = message.strip()

    patterns = [
        r"^remind\s+me\s+to\s+(.+)$",
        r"^reminder\s*:\s*(.+)$",
        r"^create\s+(?:a\s+)?reminder\s+(?:to\s+)?(.+)$",
        r"^add\s+(?:a\s+)?reminder\s+(?:to\s+)?(.+)$",
        r"^make\s+(?:a\s+)?reminder\s+(?:to\s+)?(.+)$",
    ]

    title = text

    for pattern in patterns:

        match = re.search(
            pattern,
            text,
            re.IGNORECASE
        )

        if match:

            title = match.group(1).strip()
            break

    # Remove date/time information from the title.

    title = re.sub(
        r"\b(today|tomorrow)\b",
        "",
        title,
        flags=re.IGNORECASE
    )

    title = re.sub(
        r"\b(?:at|on)\s+"
        r"(?:[01]?\d|2[0-3])"
        r"(?::[0-5]\d)?"
        r"\s*(?:am|pm)?\b",
        "",
        title,
        flags=re.IGNORECASE
    )

    title = re.sub(
        r"\b(?:at|on)\s+"
        r"(?:1[0-2]|0?[1-9])"
        r"(?:\s*:\s*[0-5]\d)?"
        r"\s*(?:am|pm)\b",
        "",
        title,
        flags=re.IGNORECASE
    )

    title = re.sub(
        r"\s+",
        " ",
        title
    )

    return title.strip(" .,:-")


# =========================================================
# EXTRACT REMINDER ID
# =========================================================

def extract_reminder_id(message):
    """
    Extract numeric reminder ID.

    Examples:
        complete reminder 5
        delete reminder #5
        reminder 5
    """

    match = re.search(
        r"\b(?:reminder\s*)?#?(\d+)\b",
        message,
        re.IGNORECASE
    )

    if match:

        return int(
            match.group(1)
        )

    return None