from datetime import datetime
from zoneinfo import ZoneInfo
from app.agent.tool_registry import register_tool
from app.agent.safety import RiskLevel
from app.tasks.task_manager import (
    create_task,
    get_tasks,
    get_completed_tasks,
    get_overdue_tasks,
    complete_task,
    delete_task,
    update_task,
    find_duplicate_task,
)
from app.reminders.reminder_manager import (
    create_reminder,
    get_reminders,
    complete_reminder,
    delete_reminder,
    find_duplicate_reminder,
)


def _validate_iso_date(date_str: str):
    if not date_str:
        return None
    try:
        datetime.strptime(date_str.strip(), "%Y-%m-%d")
        return date_str.strip()
    except ValueError:
        raise ValueError(f"Invalid date '{date_str}'. Expected YYYY-MM-DD format.")


def _validate_hhmm_time(time_str: str):
    try:
        datetime.strptime(time_str.strip(), "%H:%M")
        return time_str.strip()
    except ValueError:
        raise ValueError(f"Invalid time '{time_str}'. Expected 24-hour HH:MM format.")


@register_tool(
    name="create_task",
    description="Create a new task with title, priority (low, medium, high, urgent), optional description, category, optional due date (YYYY-MM-DD), and optional due time (HH:MM).",
    input_schema={
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "priority": {"type": "string", "enum": ["low", "medium", "high", "urgent"]},
            "due_date": {"type": "string", "description": "Optional due date in YYYY-MM-DD format"},
            "due_time": {"type": "string", "description": "Optional due time in 24h HH:MM format"},
            "description": {"type": "string", "description": "Optional task description"},
            "category": {"type": "string", "description": "Optional task category"}
        },
        "required": ["title", "priority"]
    },
    risk_level=RiskLevel.WRITE,
    requires_confirmation=False
)
def handle_create_task(
    title: str,
    priority: str = "medium",
    due_date: str = None,
    due_time: str = None,
    description: str = None,
    category: str = "General",
    session_id: str = "default",
    user_id: int = None,
):
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Task title cannot be empty.")
    valid_due = _validate_iso_date(due_date) if due_date else None
    valid_time = _validate_hhmm_time(due_time) if due_time else None

    existing = find_duplicate_task(clean_title, session_id=session_id, user_id=user_id)
    if existing:
        return {
            "duplicate": True,
            "task_id": existing["id"],
            "title": existing["title"],
            "message": f"Task '{existing['title']}' already exists (ID {existing['id']}). Skipped duplicate creation.",
        }

    task_id = create_task(
        session_id=session_id,
        user_id=user_id,
        title=clean_title,
        priority=priority,
        due_date=valid_due,
        due_time=valid_time,
        description=description,
        category=category or "General",
    )
    return {
        "task_id": task_id,
        "title": clean_title,
        "priority": priority,
        "due_date": valid_due,
        "due_time": valid_time,
        "category": category or "General",
    }


@register_tool(
    name="list_tasks",
    description="List pending tasks for the current user.",
    input_schema={
        "type": "object",
        "properties": {}
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_list_tasks(session_id: str = "default", user_id: int = None):
    tasks = get_tasks(session_id=session_id, status="pending", user_id=user_id)
    return {"tasks": [dict(t) for t in tasks], "count": len(tasks)}


@register_tool(
    name="list_completed_tasks",
    description="Find recently completed tasks for the current user.",
    input_schema={
        "type": "object",
        "properties": {
            "limit": {"type": "integer", "minimum": 1, "maximum": 50}
        }
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_list_completed_tasks(limit: int = 10, session_id: str = "default", user_id: int = None):
    tasks = get_completed_tasks(session_id=session_id, user_id=user_id, limit=limit)
    return {"tasks": tasks, "count": len(tasks)}


@register_tool(
    name="update_task",
    description="Update an existing task's priority, title, due date, due time, description, or status. You can specify task_id or title.",
    input_schema={
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"},
            "title": {"type": "string", "description": "Title of task to match if task_id is unknown"},
            "new_title": {"type": "string"},
            "priority": {"type": "string", "enum": ["low", "medium", "high", "urgent"]},
            "due_date": {"type": "string", "description": "YYYY-MM-DD format"},
            "due_time": {"type": "string", "description": "24h HH:MM format"},
            "description": {"type": "string"},
            "status": {"type": "string", "enum": ["pending", "in_progress", "completed"]}
        }
    },
    risk_level=RiskLevel.WRITE,
    requires_confirmation=False
)
def handle_update_task(
    task_id: int = None,
    title: str = None,
    new_title: str = None,
    priority: str = None,
    due_date: str = None,
    description: str = None,
    status: str = None,
    session_id: str = "default",
    user_id: int = None,
):
    if priority is not None and priority not in ("low", "medium", "high"):
        raise ValueError(f"Invalid priority '{priority}'. Must be 'low', 'medium', or 'high'.")
    if status is not None and status not in ("pending", "completed"):
        raise ValueError(f"Invalid status '{status}'. Must be 'pending' or 'completed'.")

    tasks = get_tasks(session_id=session_id, status=None, user_id=user_id)
    target_task = None

    if task_id is not None:
        for t in tasks:
            if t["id"] == task_id:
                target_task = t
                break
        if not target_task:
            raise ValueError(f"Task ID {task_id} not found for this user.")
    elif title:
        matches = [t for t in tasks if title.lower().strip() in t["title"].lower()]
        if len(matches) == 1:
            target_task = matches[0]
        elif len(matches) > 1:
            options = ", ".join(f"#{m['id']} ({m['title']})" for m in matches[:5])
            return {
                "clarification_required": True,
                "message": f"Multiple tasks match '{title}': {options}. Please specify which task ID to update.",
            }
        else:
            raise ValueError(f"No task matching '{title}' was found.")
    else:
        # Pronoun/implicit reference ("it", "that task"): check session-scoped tasks
        session_tasks = [t for t in tasks if t.get("session_id") == session_id and t.get("status") == "pending"]
        if len(session_tasks) == 1:
            target_task = session_tasks[0]
        elif len(session_tasks) > 1:
            options = ", ".join(f"#{m['id']} ({m['title']})" for m in session_tasks[:5])
            return {
                "clarification_required": True,
                "message": f"You have multiple pending tasks in this session ({options}). Which task would you like to update?",
            }
        else:
            raise ValueError("No pending task found in this session to update.")

    valid_due = _validate_iso_date(due_date) if due_date else None
    kwargs = {
        "title": new_title,
        "priority": priority,
        "due_date": valid_due,
        "description": description,
        "status": status,
        "session_id": session_id,
    }
    if user_id is not None:
        kwargs["user_id"] = user_id

    updated = update_task(target_task["id"], **kwargs)
    if not updated:
        raise ValueError(f"Task ID {target_task['id']} not found or no changes provided.")

    return {
        "task_id": target_task["id"],
        "title": new_title or target_task["title"],
        "priority": priority or target_task["priority"],
        "due_date": valid_due or target_task.get("due_date"),
        "status": status or target_task["status"],
    }


@register_tool(
    name="complete_task",
    description="Mark a task as completed.",
    input_schema={
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"}
        },
        "required": ["task_id"]
    },
    risk_level=RiskLevel.WRITE,
    requires_confirmation=False
)
def handle_complete_task(task_id: int, session_id: str = "default", user_id: int = None):
    updated = complete_task(session_id=session_id, task_id=task_id, user_id=user_id)
    if not updated:
        raise ValueError(f"Task ID {task_id} not found for this user.")
    return {"task_id": task_id, "status": "completed"}


@register_tool(
    name="delete_task",
    description="Permanently delete a task.",
    input_schema={
        "type": "object",
        "properties": {
            "task_id": {"type": "integer"}
        },
        "required": ["task_id"]
    },
    risk_level=RiskLevel.DESTRUCTIVE,
    requires_confirmation=False
)
def handle_delete_task(task_id: int, session_id: str = "default", user_id: int = None):
    kwargs = {"session_id": session_id, "task_id": task_id}
    if user_id is not None:
        kwargs["user_id"] = user_id
    deleted = delete_task(**kwargs)
    if deleted is False:
        raise ValueError(f"Task ID {task_id} not found for this user.")
    return {"task_id": task_id, "status": "deleted"}


@register_tool(
    name="create_reminder",
    description="Create a new reminder with title, date (YYYY-MM-DD), time (24h HH:MM), and optional recurrence (none, daily, weekly, monthly, custom).",
    input_schema={
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "reminder_date": {"type": "string", "description": "YYYY-MM-DD format"},
            "reminder_time": {"type": "string", "description": "HH:MM format"},
            "recurrence": {"type": "string", "enum": ["none", "daily", "weekly", "monthly", "custom"]},
            "recurrence_interval_days": {"type": "integer", "minimum": 1, "maximum": 365}
        },
        "required": ["title", "reminder_date", "reminder_time"]
    },
    risk_level=RiskLevel.WRITE,
    requires_confirmation=False
)
def handle_create_reminder(
    title: str,
    reminder_date: str,
    reminder_time: str,
    recurrence: str = "none",
    recurrence_interval_days: int = None,
    session_id: str = "default",
    user_id: int = None,
):
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Reminder title cannot be empty.")
    valid_date = _validate_iso_date(reminder_date)
    valid_time = _validate_hhmm_time(reminder_time)

    existing = find_duplicate_reminder(
        clean_title, valid_date, valid_time, session_id=session_id, user_id=user_id
    )
    if existing:
        return {
            "duplicate": True,
            "reminder_id": existing["id"],
            "title": existing["title"],
            "message": f"Reminder '{existing['title']}' at {valid_date} {valid_time} already exists (ID {existing['id']}).",
        }

    reminder_id = create_reminder(
        session_id=session_id,
        user_id=user_id,
        title=clean_title,
        reminder_date=valid_date,
        reminder_time=valid_time,
        recurrence=recurrence or "none",
        recurrence_interval_days=recurrence_interval_days,
    )
    return {
        "reminder_id": reminder_id,
        "title": clean_title,
        "reminder_date": valid_date,
        "reminder_time": valid_time,
        "recurrence": recurrence or "none",
    }


@register_tool(
    name="list_overdue_tasks",
    description="List overdue tasks that are not yet completed.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_list_overdue_tasks(session_id: str = "default", user_id: int = None):
    tasks = get_overdue_tasks(session_id=session_id, user_id=user_id)
    if not tasks:
        return "You have no overdue tasks."
    lines = [f"- #{t['id']} [{t['priority'].upper()}] {t['title']} (Due {t['due_date']})" for t in tasks]
    return "Overdue Tasks:\n" + "\n".join(lines)


@register_tool(
    name="summarize_today_schedule",
    description="Summarize today's due tasks and scheduled reminders.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_summarize_today_schedule(session_id: str = "default", user_id: int = None):
    today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
    all_tasks = get_tasks(session_id=session_id, status=None, user_id=user_id)
    today_tasks = [t for t in all_tasks if t.get("due_date") == today_str and t.get("status") != "completed"]
    all_rems = get_reminders(session_id=session_id, status="pending", user_id=user_id)
    today_rems = [r for r in all_rems if r["reminder_date"] == today_str]

    if not today_tasks and not today_rems:
        return f"Your schedule for today ({today_str}) is clear."

    parts = [f"Schedule for today ({today_str}):"]
    if today_tasks:
        parts.append("Tasks:")
        for t in today_tasks:
            time_part = f" at {t['due_time']}" if t.get("due_time") else ""
            parts.append(f"- [{t['priority'].upper()}] {t['title']}{time_part}")
    if today_rems:
        parts.append("Reminders:")
        for r in today_rems:
            parts.append(f"- {r['title']} at {r['reminder_time']}")
    return "\n".join(parts)


@register_tool(
    name="suggest_next_task",
    description="Suggest which task the user should complete first based on overdue status, priority, and deadline.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_suggest_next_task(session_id: str = "default", user_id: int = None):
    tasks = get_tasks(session_id=session_id, status=None, user_id=user_id)
    active = [t for t in tasks if t.get("status") != "completed"]
    if not active:
        return "All tasks are completed! Nothing pending right now."

    today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
    prio_rank = {"urgent": 0, "high": 1, "medium": 2, "low": 3}

    def score(t):
        due = t.get("due_date") or "9999-12-31"
        is_overdue = 0 if due < today_str else 1
        return (is_overdue, prio_rank.get(t.get("priority", "medium"), 2), due, t["id"])

    best = sorted(active, key=score)[0]
    due_info = f", due {best['due_date']}" if best.get("due_date") else ""
    return f"Recommended next task: #{best['id']} '{best['title']}' (Priority: {best['priority']}{due_info})."


@register_tool(
    name="list_reminders",
    description="List upcoming pending reminders for the current user.",
    input_schema={
        "type": "object",
        "properties": {}
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_list_reminders(session_id: str = "default", user_id: int = None):
    reminders = get_reminders(session_id=session_id, status="pending", user_id=user_id)
    return {"reminders": [dict(r) for r in reminders], "count": len(reminders)}


@register_tool(
    name="complete_reminder",
    description="Mark a reminder as completed.",
    input_schema={
        "type": "object",
        "properties": {
            "reminder_id": {"type": "integer"}
        },
        "required": ["reminder_id"]
    },
    risk_level=RiskLevel.WRITE,
    requires_confirmation=False
)
def handle_complete_reminder(reminder_id: int, session_id: str = "default", user_id: int = None):
    updated = complete_reminder(session_id=session_id, reminder_id=reminder_id, user_id=user_id)
    if not updated:
        raise ValueError(f"Reminder ID {reminder_id} not found for this user.")
    return {"reminder_id": reminder_id, "status": "completed"}


@register_tool(
    name="delete_reminder",
    description="Permanently delete a reminder.",
    input_schema={
        "type": "object",
        "properties": {
            "reminder_id": {"type": "integer"}
        },
        "required": ["reminder_id"]
    },
    risk_level=RiskLevel.DESTRUCTIVE,
    requires_confirmation=False
)
def handle_delete_reminder(reminder_id: int, session_id: str = "default", user_id: int = None):
    deleted = delete_reminder(session_id=session_id, reminder_id=reminder_id, user_id=user_id)
    if not deleted:
        raise ValueError(f"Reminder ID {reminder_id} not found for this user.")
    return {"reminder_id": reminder_id, "status": "deleted"}


from app.memory.memory_manager import add_memory, list_memories as list_mem_db, deactivate_memory


@register_tool(
    name="remember_information",
    description="Save a useful fact, preference, context, or project detail to persistent AI memory. Use this when the user explicitly asks you to remember something.",
    input_schema={
        "type": "object",
        "properties": {
            "content": {"type": "string", "description": "The information to remember."},
            "category": {"type": "string", "enum": ["preference", "project", "workflow", "goal", "instruction", "context"], "description": "Category of the information."},
            "importance": {"type": "string", "enum": ["high", "medium", "low"], "description": "Importance level."}
        },
        "required": ["content"]
    },
    risk_level=RiskLevel.WRITE,
    requires_confirmation=False
)
def remember_information_tool(
    content: str,
    category: str = "preference",
    importance: str = "medium",
    session_id: str = "default",
    user_id: int = None,
) -> str:
    result = add_memory(
        session_id=session_id,
        content=content,
        category=category,
        importance=importance,
        user_id=user_id,
    )
    return result["message"]


@register_tool(
    name="list_memories",
    description="List all active persistent memories stored by the assistant.",
    input_schema={
        "type": "object",
        "properties": {}
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def list_memories_tool(session_id: str = "default", user_id: int = None) -> str:
    memories = list_mem_db(session_id=session_id, user_id=user_id)
    if not memories:
        return "No active memories found."
    output = "Stored Memories:\n"
    for m in memories:
        output += f"- [{m['category'].upper()}] {m['content']} (Importance: {m['importance']})\n"
    return output


@register_tool(
    name="forget_information",
    description="Deactivate or forget a previously saved memory.",
    input_schema={
        "type": "object",
        "properties": {
            "content": {"type": "string", "description": "The information or topic to forget."}
        },
        "required": ["content"]
    },
    risk_level=RiskLevel.DESTRUCTIVE,
    requires_confirmation=False
)
def forget_information_tool(content: str, session_id: str = "default", user_id: int = None) -> str:
    result = deactivate_memory(session_id=session_id, content_query=content, user_id=user_id)
    return result["message"]

from app.planning.planning_manager import create_goal, list_goals, create_project_plan as db_create_plan, create_milestone, create_plan_task, get_active_tasks, add_task_dependency
from app.planning.planning_service import generate_plan
from app.planning.progress_tracker import detect_overdue_tasks
from app.planning.prioritizer import suggest_next_best_action

@register_tool(
    name="create_goal",
    description="Create a high-level goal that the user wants to achieve.",
    input_schema={
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "description": {"type": "string"}
        },
        "required": ["title"]
    },
    risk_level=RiskLevel.WRITE,
    requires_confirmation=False
)
def handle_create_goal(title: str, description: str = None):
    gid = create_goal(title, description)
    return f"Goal created with ID {gid}"

@register_tool(
    name="create_project_plan",
    description="Generate and save a structured project plan with milestones and tasks from a goal.",
    input_schema={
        "type": "object",
        "properties": {
            "goal_title": {"type": "string"},
            "goal_id": {"type": "integer"}
        },
        "required": ["goal_title"]
    },
    risk_level=RiskLevel.WRITE,
    requires_confirmation=False
)
def handle_create_project_plan(goal_title: str, goal_id: int = None):
    plan_data = generate_plan(goal_title)
    pid = db_create_plan(goal_id, plan_data["title"], plan_data.get("description"))

    for m in plan_data.get("milestones", []):
        mid = create_milestone(pid, m["title"], m.get("description"))
        for t in m.get("tasks", []):
            create_plan_task(mid, t["title"], t.get("description"), t.get("priority", "medium"), t.get("estimated_minutes", 60))

    return f"Successfully created Project Plan: {plan_data.get('title')} with tasks!"

@register_tool(
    name="get_next_action",
    description="Suggest the next best actionable task across all projects.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_get_next_action():
    from app.database.database import get_connection
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM task_dependencies")
    deps = [dict(r) for r in cursor.fetchall()]
    conn.close()

    tasks = get_active_tasks()
    best = suggest_next_best_action(tasks, deps)
    if best:
        return f"Next Best Action: {best['title']} (Priority: {best.get('priority', 'medium')})"
    return "No actionable tasks available right now."

@register_tool(
    name="detect_overdue_tasks",
    description="Detect overdue tasks in project plans.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_detect_overdue():
    tasks = get_active_tasks()
    overdue = detect_overdue_tasks(tasks)
    if not overdue:
        return "You have no overdue tasks!"
    return f"You have {len(overdue)} overdue tasks: " + ", ".join(t["title"] for t in overdue)

from app.analytics.report_generator import get_productivity_summary, generate_weekly_report
import json

@register_tool(
    name="get_productivity_summary",
    description="Get the overall productivity summary, including completion rates and priority breakdowns.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_get_productivity_summary():
    summary = get_productivity_summary()
    return f"Productivity Score: {summary.productivity_score:.1f}/100. Completion Rate: {summary.tasks.completion_rate:.1f}%. Overdue: {summary.tasks.overdue_tasks}."

@register_tool(
    name="get_task_metrics",
    description="Get the total count of completed, pending, and overdue tasks.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_get_task_metrics():
    from app.analytics.metrics import get_task_metrics as gtm
    m = gtm()
    return f"Tasks: {m.total_tasks} total, {m.completed_tasks} completed, {m.pending_tasks} pending, {m.overdue_tasks} overdue."

@register_tool(
    name="get_completion_trends",
    description="Compare task completion this week vs last week.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_get_completion_trends():
    from app.analytics.trends import get_weekly_comparison
    comp = get_weekly_comparison()
    if not comp:
        return "Not enough data for a weekly comparison."
    return f"This week: {comp['this_week']} completed. Last week: {comp['previous_week']} completed. Change: {comp['change_percentage']:.1f}%."

@register_tool(
    name="generate_weekly_report",
    description="Generate a detailed weekly productivity report.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_generate_weekly_report():
    report = generate_weekly_report()
    return json.dumps(report)

from app.web_tools.url_validator import validate_url, get_official_url


from app.web_tools.web_search import perform_web_search, WebSearchRequest
from urllib.parse import quote_plus

@register_tool(
    name="validate_url",
    description="Validates if a URL is safe and well-formed (http/https).",
    input_schema={"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]},
    risk_level=RiskLevel.READ,
    requires_confirmation=False
)
def handle_validate_url(url: str):
    is_valid = validate_url(url)
    return f"URL '{url}' is valid: {is_valid}"

@register_tool(
    name="search_web",
    description="Searches the web for the given query.",
    input_schema={"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_search_web(query: str):
    req = WebSearchRequest(query=query)
    resp = perform_web_search(req)
    if not resp.success:
        return resp.message
    # Return formatted results if any
    lines = [f"Results for '{query}':"]
    for r in resp.results:
        lines.append(f"- {r.title}: {r.url}\n  {r.snippet}")
    return "\n".join(lines)


from app.web_tools.system_tools import close_application, open_window, close_window, focus_application, switch_application
from app.web_tools.browser_tools import open_website, close_browser, search_google, search_youtube
from app.web_tools.media_tools import play_media, pause_media, resume_media, stop_media, volume_up, volume_down, mute

@register_tool(
    name='close_application',
    description='Closes a local desktop application by name.',
    input_schema={'type': 'object', 'properties': {'app_name': {'type': 'string'}}, 'required': ['app_name']},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_close_application(app_name: str):
    return close_application(app_name)

@register_tool(
    name='search_google',
    description='Searches Google for the given query in the browser.',
    input_schema={'type': 'object', 'properties': {'query': {'type': 'string'}}, 'required': ['query']},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_search_google(query: str):
    return search_google(query)

@register_tool(
    name='search_youtube',
    description='Searches YouTube for the given query in the browser.',
    input_schema={'type': 'object', 'properties': {'query': {'type': 'string'}}, 'required': ['query']},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_search_youtube(query: str):
    return search_youtube(query)

@register_tool(
    name='close_browser',
    description='Closes all known browser instances forcefully but safely.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_close_browser():
    return close_browser()

@register_tool(
    name='play_media',
    description='Plays media. If a query is given, it searches YouTube and plays it. If no query, just presses play.',
    input_schema={'type': 'object', 'properties': {'query': {'type': 'string'}}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_play_media(query: str = None):
    return play_media(query)

@register_tool(
    name='pause_media',
    description='Pauses the currently playing media.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_pause_media():
    return pause_media()

@register_tool(
    name='resume_media',
    description='Resumes the currently paused media.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_resume_media():
    return resume_media()

@register_tool(
    name='stop_media',
    description='Stops the currently playing media.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_stop_media():
    return stop_media()

@register_tool(
    name='volume_up',
    description='Increases the system volume.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_volume_up():
    return volume_up()

@register_tool(
    name='volume_down',
    description='Decreases the system volume.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_volume_down():
    return volume_down()

@register_tool(
    name='mute',
    description='Mutes the system volume.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_mute():
    return mute()

@register_tool(
    name='open_window',
    description='Opens the most recent window (switch application).',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_open_window():
    return open_window()

@register_tool(
    name='close_window',
    description='Closes the active window using Alt+F4.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_close_window():
    return close_window()

@register_tool(
    name='focus_application',
    description='Brings the specified application to focus.',
    input_schema={'type': 'object', 'properties': {'app_name': {'type': 'string'}}, 'required': ['app_name']},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_focus_application(app_name: str):
    return focus_application(app_name)

@register_tool(
    name='switch_application',
    description='Switches to the last active application using Alt+Tab.',
    input_schema={'type': 'object', 'properties': {}},
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_switch_application():
    return switch_application()






@register_tool(
    name="open_application",
    description="Opens a local desktop application by name (e.g., vs code, notepad, calculator).",
    input_schema={
        "type": "object",
        "properties": {
            "app_name": {"type": "string"}
        },
        "required": ["app_name"]
    },
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_open_application(app_name: str):
    return open_application(app_name)

@register_tool(
    name="open_website",
    description="Opens a given website URL in the browser.",
    input_schema={
        "type": "object",
        "properties": {
            "url": {"type": "string"}
        },
        "required": ["url"]
    },
    risk_level=RiskLevel.EXTERNAL,
    requires_confirmation=False
)
def handle_open_website(url: str):
    return open_website(url)

@register_tool(
    name="list_documents",
    description="List uploaded documents belonging to the current user.",
    input_schema={"type": "object", "properties": {}},
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_list_documents(session_id: str = "default", user_id: int = None):
    from app.database.database import SessionLocal
    from app.models.orm import Document

    if user_id is None:
        return {"documents": [], "count": 0}
    with SessionLocal() as db:
        docs = (
            db.query(Document)
            .filter(Document.user_id == user_id)
            .order_by(Document.id.desc())
            .all()
        )
        items = [
            {
                "id": d.id,
                "filename": d.filename,
                "file_type": d.file_type,
                "file_size": d.file_size,
                "status": d.status,
            }
            for d in docs
        ]
        return {"documents": items, "count": len(items)}


@register_tool(
    name="summarize_document",
    description="Summarize one of the user's uploaded documents by document_id.",
    input_schema={
        "type": "object",
        "properties": {"document_id": {"type": "integer"}},
        "required": ["document_id"],
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_summarize_document(document_id: int, session_id: str = "default", user_id: int = None):
    from app.database.database import SessionLocal
    from app.documents.service import summarize_document_text
    from app.models.orm import Document, DocumentChunk

    if user_id is None:
        raise ValueError("Authentication required to access documents.")
    with SessionLocal() as db:
        doc = (
            db.query(Document)
            .filter(Document.id == document_id, Document.user_id == user_id)
            .first()
        )
        if not doc:
            raise ValueError(f"Document #{document_id} not found for this user.")
        chunks = [
            c.text
            for c in db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index.asc())
            .all()
        ]
        summary = summarize_document_text(doc.filename, chunks)
        doc.summary = summary
        db.commit()
        return {"document_id": doc.id, "filename": doc.filename, "summary": summary}


@register_tool(
    name="extract_document_key_points",
    description="Extract key topics, decisions, dates, names, and action items from a user's uploaded document.",
    input_schema={
        "type": "object",
        "properties": {"document_id": {"type": "integer"}},
        "required": ["document_id"],
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_extract_document_key_points(document_id: int, session_id: str = "default", user_id: int = None):
    from app.database.database import SessionLocal
    from app.documents.service import extract_key_points
    from app.models.orm import Document, DocumentChunk

    if user_id is None:
        raise ValueError("Authentication required to access documents.")
    with SessionLocal() as db:
        doc = (
            db.query(Document)
            .filter(Document.id == document_id, Document.user_id == user_id)
            .first()
        )
        if not doc:
            raise ValueError(f"Document #{document_id} not found for this user.")
        chunks = [
            c.text
            for c in db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index.asc())
            .all()
        ]
        key_points = extract_key_points(doc.filename, chunks)
        doc.key_points = key_points
        db.commit()
        return {"document_id": doc.id, "filename": doc.filename, "key_points": key_points}


@register_tool(
    name="ask_document",
    description="Answer a question grounded in one of the user's uploaded documents.",
    input_schema={
        "type": "object",
        "properties": {
            "document_id": {"type": "integer"},
            "question": {"type": "string", "minLength": 1},
        },
        "required": ["document_id", "question"],
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_ask_document(document_id: int, question: str, session_id: str = "default", user_id: int = None):
    from app.database.database import SessionLocal
    from app.documents.service import answer_document_question_detailed
    from app.models.orm import Document, DocumentChunk

    if user_id is None:
        raise ValueError("Authentication required to access documents.")
    if not question or not str(question).strip():
        raise ValueError("Question must not be empty.")
    with SessionLocal() as db:
        doc = (
            db.query(Document)
            .filter(Document.id == document_id, Document.user_id == user_id)
            .first()
        )
        if not doc:
            raise ValueError(f"Document #{document_id} not found for this user.")
        chunk_rows = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index.asc())
            .all()
        )
        res = answer_document_question_detailed(doc.filename, chunk_rows, question.strip())
        return {
            "document_id": doc.id,
            "filename": doc.filename,
            "answer": res["answer"],
            "references": res["references"],
        }


@register_tool(
    name="get_analytics_summary",
    description="Retrieve real productivity, task completion, AI usage, document processing, and PC performance analytics for the current user.",
    input_schema={
        "type": "object",
        "properties": {
            "range_key": {"type": "string", "enum": ["today", "7d", "30d"]}
        },
    },
    risk_level=RiskLevel.READ,
    requires_confirmation=False,
)
def handle_get_analytics_summary(range_key: str = "7d", session_id: str = "default", user_id: int = None):
    from app.analytics.dashboard_service import get_combined_analytics_dashboard
    from app.database.database import SessionLocal

    if user_id is None:
        raise ValueError("Authentication required to access analytics.")
    with SessionLocal() as db:
        data = get_combined_analytics_dashboard(db, user_id, range_key=range_key)
        prod = data["productivity"]
        ai = data["ai_usage"]
        docs = data["documents"]
        pc = data["pc_performance"]
        top_tool = ai["top_tools"][0]["tool"] if ai["top_tools"] else "none"
        avg_cpu = pc["averages"]["cpu_percent"]
        avg_ram = pc["averages"]["ram_percent"]
        pc_text = (
            f"Avg CPU {avg_cpu}%, Avg RAM {avg_ram}% ({pc['snapshot_count']} snapshots)"
            if pc["monitoring_available"]
            else "No PC snapshots recorded"
        )
        return (
            f"Analytics Summary ({data['start_date']} to {data['end_date']}):\n"
            f"- Tasks: {prod['completed_tasks']}/{prod['total_tasks']} completed ({prod['completion_rate']}%), {prod['overdue_tasks']} overdue\n"
            f"- Reminders: {prod['reminders']['completed']}/{prod['reminders']['total']} completed, {prod['reminders']['upcoming']} upcoming\n"
            f"- AI Usage: {ai['total_interactions']} interactions, {ai['total_tool_invocations']} tool runs (most used: {top_tool})\n"
            f"- Documents: {docs['total_documents']} total ({docs['processed_documents']} indexed, {docs['summarized_documents']} summarized)\n"
            f"- PC Performance: {pc_text}"
        )


import app.agent.file_tools
import app.agent.system_info_tools
