from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models.orm import (
    ChatMessage,
    Document,
    PCMetricSnapshot,
    PendingConfirmation,
    Reminder,
    Task,
    ToolActivity,
)

IST = ZoneInfo("Asia/Kolkata")


def resolve_date_range(
    range_key: str = "7d",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Tuple[datetime, datetime, str, str, List[date]]:
    today = datetime.now(IST).date()
    rk = (range_key or "7d").strip().lower()

    if rk == "today":
        s_date, e_date = today, today
    elif rk == "7d":
        s_date, e_date = today - timedelta(days=6), today
    elif rk == "30d":
        s_date, e_date = today - timedelta(days=29), today
    elif rk == "custom":
        if not start_date or not end_date:
            raise ValueError("Custom range requires both start_date and end_date (YYYY-MM-DD).")
        try:
            s_date = date.fromisoformat(start_date)
            e_date = date.fromisoformat(end_date)
        except ValueError:
            raise ValueError("Invalid date format. Use YYYY-MM-DD.")
        if s_date > e_date:
            raise ValueError("start_date cannot be after end_date.")
        if (e_date - s_date).days > 365:
            raise ValueError("Date range cannot exceed 365 days.")
    else:
        raise ValueError("Invalid range parameter. Allowed values: today, 7d, 30d, custom.")

    start_dt = datetime.combine(s_date, time.min).replace(tzinfo=timezone.utc)
    end_dt = datetime.combine(e_date, time.max).replace(tzinfo=timezone.utc)
    num_days = (e_date - s_date).days + 1
    days_list = [s_date + timedelta(days=i) for i in range(num_days)]
    return start_dt, end_dt, s_date.isoformat(), e_date.isoformat(), days_list


def _in_str_range(date_str: Optional[str], start_str: str, end_str: str) -> bool:
    if not date_str:
        return False
    d_part = date_str[:10]
    return start_str <= d_part <= end_str


def get_productivity_analytics(
    db: Session,
    user_id: int,
    start_str: str,
    end_str: str,
    days_list: List[date],
) -> Dict[str, Any]:
    today_str = datetime.now(IST).strftime("%Y-%m-%d")
    tasks = db.query(Task).filter(Task.user_id == user_id).all()
    reminders = db.query(Reminder).filter(Reminder.user_id == user_id).all()

    # Overall workspace task counts + range-filtered activity
    total_tasks = len(tasks)
    completed_tasks = sum(1 for t in tasks if t.status == "completed")
    in_progress_tasks = sum(1 for t in tasks if t.status == "in_progress")
    pending_tasks = sum(1 for t in tasks if t.status == "pending")
    overdue_tasks = sum(
        1 for t in tasks if t.status != "completed" and t.due_date and t.due_date < today_str
    )
    completion_rate = round((completed_tasks / total_tasks) * 100, 1) if total_tasks > 0 else 0.0

    prio_counts = Counter((t.priority or "medium").lower() for t in tasks)
    priority_distribution = [
        {"name": p, "count": prio_counts.get(p, 0)}
        for p in ("urgent", "high", "medium", "low")
    ]

    cat_counts = Counter((t.category or "General") for t in tasks)
    category_distribution = [
        {"name": k, "count": v}
        for k, v in sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    status_distribution = [
        {"name": "Completed", "count": completed_tasks},
        {"name": "In Progress", "count": in_progress_tasks},
        {"name": "Pending", "count": pending_tasks},
        {"name": "Overdue", "count": overdue_tasks},
    ]

    # Daily trend across selected days_list
    completed_by_day = Counter()
    created_by_day = Counter()
    for t in tasks:
        if t.completed_at:
            c_day = t.completed_at.date().isoformat()
            if start_str <= c_day <= end_str:
                completed_by_day[c_day] += 1
        if t.created_at:
            cr_day = t.created_at.date().isoformat()
            if start_str <= cr_day <= end_str:
                created_by_day[cr_day] += 1

    daily_trend = []
    for d in days_list:
        d_str = d.isoformat()
        comp = completed_by_day.get(d_str, 0)
        created = created_by_day.get(d_str, 0)
        day_score = min(100, comp * 25) if comp > 0 else 0
        daily_trend.append(
            {
                "date": d_str,
                "day": d.strftime("%b %d") if len(days_list) > 7 else d.strftime("%a"),
                "completed": comp,
                "created": created,
                "productivity": day_score,
            }
        )

    # Reminders
    total_reminders = len(reminders)
    completed_reminders = sum(1 for r in reminders if r.status == "completed")
    dismissed_reminders = sum(1 for r in reminders if r.status == "dismissed")
    pending_reminders = sum(1 for r in reminders if r.status == "pending")
    upcoming_reminders = sum(
        1 for r in reminders if r.status == "pending" and r.reminder_date >= today_str
    )
    overdue_reminders = sum(
        1 for r in reminders if r.status == "pending" and r.reminder_date < today_str
    )
    reminder_completion_rate = (
        round((completed_reminders / total_reminders) * 100, 1) if total_reminders > 0 else 0.0
    )

    summary = (
        f"{completed_tasks} of {total_tasks} tasks completed ({completion_rate}%), "
        f"{overdue_tasks} overdue; {completed_reminders} of {total_reminders} reminders completed."
    )

    return {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "pending_tasks": pending_tasks,
        "in_progress_tasks": in_progress_tasks,
        "overdue_tasks": overdue_tasks,
        "completion_rate": completion_rate,
        "productivity_score": round(completion_rate),
        "priority_distribution": priority_distribution,
        "category_distribution": category_distribution,
        "status_distribution": status_distribution,
        "daily_trend": daily_trend,
        "reminders": {
            "total": total_reminders,
            "completed": completed_reminders,
            "dismissed": dismissed_reminders,
            "pending": pending_reminders,
            "upcoming": upcoming_reminders,
            "overdue": overdue_reminders,
            "completion_rate": reminder_completion_rate,
        },
        "summary": summary,
    }


def get_ai_analytics(
    db: Session,
    user_id: int,
    start_str: str,
    end_str: str,
    days_list: List[date],
) -> Dict[str, Any]:
    chat_rows = db.query(ChatMessage.created_at).filter(ChatMessage.user_id == user_id).all()
    total_interactions = sum(
        1 for (dt,) in chat_rows if dt and start_str <= dt.date().isoformat() <= end_str
    )

    activities = db.query(ToolActivity).filter(ToolActivity.user_id == user_id).all()
    in_range_acts = [a for a in activities if _in_str_range(a.timestamp, start_str, end_str)]

    total_tool_invocations = len(in_range_acts)
    successful_executions = sum(1 for a in in_range_acts if (a.status or "").upper() == "SUCCESS")
    failed_executions = sum(
        1 for a in in_range_acts if (a.status or "").upper() in ("ERROR", "FAILED", "REJECTED")
    )
    confirmation_required_actions = sum(
        1 for a in in_range_acts if (a.status or "").upper() == "PENDING_CONFIRMATION"
    ) + db.query(PendingConfirmation).filter(PendingConfirmation.user_id == user_id).count()

    tool_stats: Dict[str, Dict[str, int]] = {}
    day_counts = Counter()
    doc_tool_usage = 0
    for a in in_range_acts:
        tname = a.tool_name or "unknown"
        if tname not in tool_stats:
            tool_stats[tname] = {"tool": tname, "count": 0, "success": 0, "failed": 0}
        tool_stats[tname]["count"] += 1
        if (a.status or "").upper() == "SUCCESS":
            tool_stats[tname]["success"] += 1
        elif (a.status or "").upper() in ("ERROR", "FAILED", "REJECTED"):
            tool_stats[tname]["failed"] += 1

        if tname in ("summarize_document", "extract_document_key_points", "ask_document", "list_documents"):
            doc_tool_usage += 1

        if a.timestamp:
            day_counts[a.timestamp[:10]] += 1

    top_tools = sorted(tool_stats.values(), key=lambda x: x["count"], reverse=True)[:10]
    daily_activity = [
        {
            "date": d.isoformat(),
            "day": d.strftime("%b %d") if len(days_list) > 7 else d.strftime("%a"),
            "invocations": day_counts.get(d.isoformat(), 0),
        }
        for d in days_list
    ]

    return {
        "total_interactions": total_interactions,
        "total_tool_invocations": total_tool_invocations,
        "successful_executions": successful_executions,
        "failed_executions": failed_executions,
        "confirmation_required_actions": confirmation_required_actions,
        "document_tool_usage": doc_tool_usage,
        "top_tools": top_tools,
        "daily_activity": daily_activity,
    }


def get_document_analytics(
    db: Session,
    user_id: int,
    start_str: str,
    end_str: str,
    days_list: List[date],
) -> Dict[str, Any]:
    docs = db.query(Document).filter(Document.user_id == user_id).all()
    total_documents = len(docs)
    processed_documents = sum(1 for d in docs if (d.status or "").upper() == "INDEXED")
    failed_documents = total_documents - processed_documents
    summarized_count = sum(1 for d in docs if bool(d.summary and d.summary.strip()))
    key_points_count = sum(1 for d in docs if bool(d.key_points and d.key_points.strip()))

    type_counts = Counter((d.file_type or "unknown").lower() for d in docs)
    by_file_type = [{"file_type": k.upper(), "count": v} for k, v in sorted(type_counts.items())]

    qa_runs = (
        db.query(ToolActivity)
        .filter(ToolActivity.user_id == user_id, ToolActivity.tool_name == "ask_document")
        .count()
    )

    uploads_by_day = Counter()
    for d in docs:
        if d.indexed_at:
            day_s = d.indexed_at.date().isoformat()
            if start_str <= day_s <= end_str:
                uploads_by_day[day_s] += 1

    upload_trend = [
        {
            "date": d.isoformat(),
            "day": d.strftime("%b %d") if len(days_list) > 7 else d.strftime("%a"),
            "uploads": uploads_by_day.get(d.isoformat(), 0),
        }
        for d in days_list
    ]

    return {
        "total_documents": total_documents,
        "processed_documents": processed_documents,
        "failed_documents": failed_documents,
        "summarized_documents": summarized_count,
        "key_points_extracted": key_points_count,
        "qa_activity": qa_runs,
        "by_file_type": by_file_type,
        "upload_trend": upload_trend,
    }


def get_pc_performance_analytics(
    db: Session,
    user_id: int,
    start_dt: datetime,
    end_dt: datetime,
) -> Dict[str, Any]:
    from local_agent.server import local_agent_manager

    start_naive = start_dt.replace(tzinfo=None)
    end_naive = end_dt.replace(tzinfo=None)

    rows = (
        db.query(PCMetricSnapshot)
        .filter(
            PCMetricSnapshot.user_id == user_id,
            PCMetricSnapshot.recorded_at >= start_naive,
            PCMetricSnapshot.recorded_at <= end_naive,
        )
        .order_by(PCMetricSnapshot.recorded_at.desc())
        .limit(60)
        .all()
    )
    rows = list(reversed(rows))

    if not rows:
        return {
            "monitoring_available": False,
            "agent_connected": local_agent_manager.is_connected(user_id),
            "snapshot_count": 0,
            "latest_updated_at": None,
            "averages": {
                "cpu_percent": None,
                "ram_percent": None,
                "disk_percent": None,
                "battery_percent": None,
            },
            "peaks": {
                "cpu_percent": None,
                "ram_percent": None,
                "disk_percent": None,
            },
            "history": [],
        }

    cpu_vals = [r.cpu_percent for r in rows if r.cpu_percent is not None]
    ram_vals = [r.ram_percent for r in rows if r.ram_percent is not None]
    disk_vals = [r.disk_percent for r in rows if r.disk_percent is not None]
    batt_vals = [r.battery_percent for r in rows if r.battery_percent is not None]

    return {
        "monitoring_available": True,
        "agent_connected": local_agent_manager.is_connected(user_id),
        "snapshot_count": len(rows),
        "latest_updated_at": rows[-1].recorded_at.isoformat(),
        "averages": {
            "cpu_percent": round(sum(cpu_vals) / len(cpu_vals), 1) if cpu_vals else None,
            "ram_percent": round(sum(ram_vals) / len(ram_vals), 1) if ram_vals else None,
            "disk_percent": round(sum(disk_vals) / len(disk_vals), 1) if disk_vals else None,
            "battery_percent": round(sum(batt_vals) / len(batt_vals), 1) if batt_vals else None,
        },
        "peaks": {
            "cpu_percent": round(max(cpu_vals), 1) if cpu_vals else None,
            "ram_percent": round(max(ram_vals), 1) if ram_vals else None,
            "disk_percent": round(max(disk_vals), 1) if disk_vals else None,
        },
        "history": [
            {
                "recorded_at": r.recorded_at.isoformat(),
                "label": r.recorded_at.strftime("%H:%M:%S"),
                "cpu_percent": r.cpu_percent,
                "ram_percent": r.ram_percent,
                "disk_percent": r.disk_percent,
                "battery_percent": r.battery_percent,
                "network_connected": r.network_connected,
            }
            for r in rows
        ],
    }


def get_combined_analytics_dashboard(
    db: Session,
    user_id: int,
    range_key: str = "7d",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    start_dt, end_dt, start_str, end_str, days_list = resolve_date_range(
        range_key=range_key, start_date=start_date, end_date=end_date
    )
    return {
        "range": range_key,
        "start_date": start_str,
        "end_date": end_str,
        "last_updated": datetime.now(timezone.utc).isoformat(),
        "productivity": get_productivity_analytics(db, user_id, start_str, end_str, days_list),
        "ai_usage": get_ai_analytics(db, user_id, start_str, end_str, days_list),
        "documents": get_document_analytics(db, user_id, start_str, end_str, days_list),
        "pc_performance": get_pc_performance_analytics(db, user_id, start_dt, end_dt),
    }
