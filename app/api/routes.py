from datetime import datetime, timedelta, timezone
from typing import List, Optional
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, UploadFile, status
from sqlalchemy import case, text
from sqlalchemy.orm import Session

from app.agent.agent import handle_request
from app.agent.models import AgentRequest
from app.ai.assistant import save_chat_history
from app.auth.dependencies import get_current_user
from app.config import DOCUMENT_STORAGE_DIR, ENVIRONMENT, GEMINI_API_KEY, MAX_DOCUMENT_SIZE_BYTES
from app.database.database import get_db
from app.documents.service import (
    answer_document_question_detailed,
    answer_multi_document_question,
    chunk_segments,
    compute_file_hash,
    delete_secure_document_file,
    extract_key_points,
    extract_structured_segments,
    save_secure_document_file,
    summarize_document_text,
    validate_upload_file,
)
from app.memory.memory_manager import contains_sensitive_info
from app.models.orm import (
    ChatMessage,
    ChatSession,
    Document,
    DocumentChunk,
    Memory,
    Notification,
    PCMetricSnapshot,
    Reminder,
    Task,
    ToolActivity,
    User,
    UserPreference,
)
from app.reminders.reminder_manager import advance_recurring_date
from app.schemas.api_schemas import (
    ChatMessageOut,
    ChatRequest,
    ChatSessionCreate,
    ChatSessionOut,
    DocumentAskRequest,
    DocumentMultiAskRequest,
    DocumentOut,
    MemoryCreate,
    MemoryOut,
    NotificationOut,
    PCActionRequest,
    PCProcessTerminateRequest,
    ReminderCreate,
    ReminderOut,
    ReminderUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
    ToolActivityOut,
    UserPreferenceOut,
    UserPreferenceUpdate,
)

router = APIRouter()


def resolve_session_id(
    session_id: Optional[str] = Query(default=None),
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-Id"),
) -> str:
    return (x_session_id or session_id or "default").strip() or "default"


def _scoped_session(user_id: int, session_id: str) -> str:
    return f"user:{user_id}:{session_id}"


# ============================================================
# 1. HEALTH (Public)
# ============================================================

@router.get("/")
def home():
    return {"message": "Intelligent AI Personal Computer Assistant API is running!"}


@router.get("/health")
@router.get("/api/health")
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
        dialect = db.bind.dialect.name if db.bind else "unknown"
    except Exception:
        db_status = "error"
        dialect = "unknown"

    return {
        "status": "ok",
        "database": db_status,
        "database_dialect": dialect,
        "environment": ENVIRONMENT,
        "gemini_configured": bool(GEMINI_API_KEY),
    }


# ============================================================
# 2. LEGACY CHAT (Preserved for Streamlit & legacy tests)
# ============================================================

@router.post("/chat")
def legacy_chat(request: ChatRequest):
    agent_req = AgentRequest(
        message=request.message,
        source=request.source,
        session_id=request.session_id,
    )
    result = handle_request(agent_req)
    try:
        if result and "message" in result:
            save_chat_history(request.session_id, request.message, result["message"])
    except Exception as e:
        print("Failed to save chat history:", e)
    return result


# ============================================================
# 3. PROTECTED AI CHAT & SESSIONS / HISTORY
# ============================================================

def _upsert_chat_session(db: Session, user_id: int, scoped_id: str, first_message: str = ""):
    sess = (
        db.query(ChatSession)
        .filter(ChatSession.id == scoped_id, ChatSession.user_id == user_id)
        .first()
    )
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if not sess:
        title = first_message.strip()[:40] if first_message.strip() else "New Conversation"
        sess = ChatSession(
            id=scoped_id,
            user_id=user_id,
            title=title,
            created_at=now,
            updated_at=now,
        )
        db.add(sess)
    else:
        sess.updated_at = now
    db.commit()


@router.post("/api/chat")
def protected_chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_sid = _scoped_session(current_user.id, request.session_id)
    _upsert_chat_session(db, current_user.id, scoped_sid, request.message)

    agent_req = AgentRequest(
        message=request.message,
        source=request.source,
        session_id=request.session_id,
        user_id=current_user.id,
    )
    result = handle_request(agent_req)

    if result and "message" in result:
        msg = ChatMessage(
            user_id=current_user.id,
            session_id=request.session_id,
            user_message=request.message,
            assistant_response=result["message"],
        )
        db.add(msg)
        db.commit()

    return result


@router.get("/api/chat/sessions", response_model=List[ChatSessionOut])
def list_chat_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(ChatSession)
        .filter(ChatSession.user_id == current_user.id)
        .order_by(ChatSession.updated_at.desc())
        .all()
    )


@router.post("/api/chat/sessions", response_model=ChatSessionOut, status_code=status.HTTP_201_CREATED)
def create_chat_session(
    payload: ChatSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    scoped_sid = _scoped_session(current_user.id, payload.id)
    existing = (
        db.query(ChatSession)
        .filter(ChatSession.id == scoped_sid, ChatSession.user_id == current_user.id)
        .first()
    )
    if existing:
        return existing
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    sess = ChatSession(
        id=scoped_sid,
        user_id=current_user.id,
        title=payload.title,
        created_at=now,
        updated_at=now,
    )
    db.add(sess)
    db.commit()
    db.refresh(sess)
    return sess


@router.get("/api/chat/history", response_model=List[ChatMessageOut])
def get_session_chat_history(
    session_id: str = Depends(resolve_session_id),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(ChatMessage)
        .filter(
            ChatMessage.user_id == current_user.id,
            ChatMessage.session_id == session_id,
        )
        .order_by(ChatMessage.id.asc())
        .limit(limit)
        .all()
    )


@router.delete("/api/chat/history")
def clear_session_chat_history(
    session_id: str = Depends(resolve_session_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deleted = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.user_id == current_user.id,
            ChatMessage.session_id == session_id,
        )
        .delete()
    )
    db.commit()
    return {"success": True, "deleted": deleted}


# ============================================================
# 4. PROTECTED TASKS (User-Isolated)
# ============================================================

@router.get("/api/tasks", response_model=List[TaskOut])
def list_tasks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    overdue_only: bool = Query(default=False),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
    query = db.query(Task).filter(Task.user_id == current_user.id)
    if status_filter and status_filter != "all":
        query = query.filter(Task.status == status_filter)
    if priority and priority != "all":
        query = query.filter(Task.priority == priority)
    if category and category != "all":
        query = query.filter(Task.category == category)
    if overdue_only:
        query = query.filter(
            Task.status != "completed",
            Task.due_date.isnot(None),
            Task.due_date != "",
            Task.due_date < today_str,
        )
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Task.title.ilike(term))
            | (Task.description.ilike(term))
            | (Task.category.ilike(term))
        )

    is_asc = sort_order.lower() == "asc"
    if sort_by == "priority":
        prio_expr = case(
            (Task.priority == "urgent", 0),
            (Task.priority == "high", 1),
            (Task.priority == "medium", 2),
            (Task.priority == "low", 3),
            else_=4,
        )
        query = query.order_by(prio_expr.asc() if is_asc else prio_expr.desc(), Task.id.desc())
    elif sort_by == "deadline":
        null_last = case((Task.due_date.is_(None), 1), (Task.due_date == "", 1), else_=0)
        query = query.order_by(
            null_last.asc(),
            Task.due_date.asc() if is_asc else Task.due_date.desc(),
            Task.id.desc(),
        )
    else:
        query = query.order_by(Task.id.asc() if is_asc else Task.id.desc())

    return query.offset(offset).limit(limit).all()


@router.post("/api/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task_api(
    payload: TaskCreate,
    header_session: str = Depends(resolve_session_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sid = header_session if header_session != "default" else payload.session_id
    clean_title = payload.title.strip()
    dup = (
        db.query(Task)
        .filter(
            Task.user_id == current_user.id,
            Task.status != "completed",
            Task.title.ilike(clean_title),
        )
        .first()
    )
    if dup and dup.title.strip().lower() == clean_title.lower():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An active task named '{clean_title}' already exists.",
        )

    task = Task(
        user_id=current_user.id,
        session_id=sid,
        title=clean_title,
        description=payload.description,
        priority=payload.priority,
        status=payload.status,
        category=payload.category or "General",
        due_date=payload.due_date,
        due_time=payload.due_time,
        completed_at=(
            datetime.now(timezone.utc).replace(tzinfo=None)
            if payload.status == "completed"
            else None
        ),
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.put("/api/tasks/{task_id}", response_model=TaskOut)
def update_task_api(
    task_id: int,
    payload: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.user_id == current_user.id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if payload.title is not None:
        task.title = payload.title.strip()
    if payload.description is not None:
        task.description = payload.description
    if payload.priority is not None:
        task.priority = payload.priority
    if payload.category is not None:
        task.category = payload.category
    if payload.due_date is not None:
        task.due_date = payload.due_date
    if payload.due_time is not None:
        task.due_time = payload.due_time
    if payload.status is not None:
        task.status = payload.status
        task.completed_at = (
            datetime.now(timezone.utc).replace(tzinfo=None)
            if payload.status == "completed"
            else None
        )

    db.commit()
    db.refresh(task)
    return task


@router.delete("/api/tasks/{task_id}")
def delete_task_api(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.user_id == current_user.id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()
    return {"success": True, "deleted_id": task_id}


# ============================================================
# 5. PROTECTED REMINDERS (User-Isolated)
# ============================================================

@router.get("/api/reminders", response_model=List[ReminderOut])
def list_reminders_api(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Reminder).filter(Reminder.user_id == current_user.id)
    if status_filter and status_filter != "all":
        query = query.filter(Reminder.status == status_filter)
    return query.order_by(Reminder.reminder_date.asc(), Reminder.reminder_time.asc()).all()


@router.post("/api/reminders", response_model=ReminderOut, status_code=status.HTTP_201_CREATED)
def create_reminder_api(
    payload: ReminderCreate,
    header_session: str = Depends(resolve_session_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sid = header_session if header_session != "default" else payload.session_id
    clean_title = payload.title.strip()
    dup = (
        db.query(Reminder)
        .filter(
            Reminder.user_id == current_user.id,
            Reminder.status == "pending",
            Reminder.reminder_date == payload.reminder_date,
            Reminder.reminder_time == payload.reminder_time,
        )
        .all()
    )
    if any(r.title.strip().lower() == clean_title.lower() for r in dup):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Reminder '{clean_title}' at {payload.reminder_date} {payload.reminder_time} already exists.",
        )

    reminder = Reminder(
        user_id=current_user.id,
        session_id=sid,
        title=clean_title,
        reminder_date=payload.reminder_date,
        reminder_time=payload.reminder_time,
        recurrence=payload.recurrence,
        recurrence_interval_days=payload.recurrence_interval_days,
        status="pending",
    )
    db.add(reminder)
    db.commit()
    db.refresh(reminder)
    return reminder


@router.put("/api/reminders/{reminder_id}", response_model=ReminderOut)
def update_reminder_api(
    reminder_id: int,
    payload: ReminderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reminder = (
        db.query(Reminder)
        .filter(Reminder.id == reminder_id, Reminder.user_id == current_user.id)
        .first()
    )
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")

    prev_status = reminder.status
    if payload.title is not None:
        reminder.title = payload.title.strip()
    if payload.reminder_date is not None:
        reminder.reminder_date = payload.reminder_date
    if payload.reminder_time is not None:
        reminder.reminder_time = payload.reminder_time
    if payload.recurrence is not None:
        reminder.recurrence = payload.recurrence
    if payload.recurrence_interval_days is not None:
        reminder.recurrence_interval_days = payload.recurrence_interval_days
    if payload.status is not None:
        reminder.status = payload.status

    # Advance recurring reminder safely when completed or dismissed (without creating duplicates)
    if (
        prev_status == "pending"
        and reminder.status in ("completed", "dismissed")
        and (reminder.recurrence or "none") != "none"
    ):
        next_date = advance_recurring_date(
            reminder.reminder_date,
            reminder.recurrence,
            reminder.recurrence_interval_days,
        )
        exists_next = (
            db.query(Reminder)
            .filter(
                Reminder.user_id == current_user.id,
                Reminder.status == "pending",
                Reminder.reminder_date == next_date,
                Reminder.reminder_time == reminder.reminder_time,
                Reminder.title == reminder.title,
            )
            .first()
        )
        if not exists_next:
            db.add(
                Reminder(
                    user_id=current_user.id,
                    session_id=reminder.session_id,
                    title=reminder.title,
                    reminder_date=next_date,
                    reminder_time=reminder.reminder_time,
                    recurrence=reminder.recurrence,
                    recurrence_interval_days=reminder.recurrence_interval_days,
                    status="pending",
                )
            )

    db.commit()
    db.refresh(reminder)
    return reminder


@router.delete("/api/reminders/{reminder_id}")
def delete_reminder_api(
    reminder_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reminder = (
        db.query(Reminder)
        .filter(Reminder.id == reminder_id, Reminder.user_id == current_user.id)
        .first()
    )
    if not reminder:
        raise HTTPException(status_code=404, detail="Reminder not found")
    db.delete(reminder)
    db.commit()
    return {"success": True, "deleted_id": reminder_id}


# ============================================================
# 6. PROTECTED PERSONAL MEMORY (User-Isolated)
# ============================================================

@router.get("/api/memory", response_model=List[MemoryOut])
def list_memories_api(
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Memory).filter(Memory.user_id == current_user.id, Memory.active == 1)
    if category and category != "all":
        query = query.filter(Memory.category == category)
    if search:
        query = query.filter(Memory.content.ilike(f"%{search.strip()}%"))
    return query.order_by(Memory.id.desc()).all()


@router.post("/api/memory", response_model=MemoryOut, status_code=status.HTTP_201_CREATED)
def create_memory_api(
    payload: MemoryCreate,
    header_session: str = Depends(resolve_session_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sid = header_session if header_session != "default" else payload.session_id
    if contains_sensitive_info(payload.content):
        raise HTTPException(
            status_code=400,
            detail="Refused to store sensitive information in personal memory.",
        )

    mem = Memory(
        user_id=current_user.id,
        session_id=sid,
        content=payload.content.strip(),
        category=payload.category,
        importance=payload.importance,
        source="explicit",
        active=1,
    )
    db.add(mem)
    db.commit()
    db.refresh(mem)
    return mem


@router.delete("/api/memory/{memory_id}")
def delete_memory_api(
    memory_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mem = (
        db.query(Memory)
        .filter(Memory.id == memory_id, Memory.user_id == current_user.id, Memory.active == 1)
        .first()
    )
    if not mem:
        raise HTTPException(status_code=404, detail="Memory not found")
    mem.active = 0
    mem.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return {"success": True, "deleted_id": memory_id}


# ============================================================
# 7. PROTECTED DOCUMENTS (User-Isolated)
# ============================================================

@router.get("/api/documents", response_model=List[DocumentOut])
def list_documents_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Document)
        .filter(Document.user_id == current_user.id)
        .order_by(Document.id.desc())
        .all()
    )


@router.post("/api/documents/upload", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document_api(
    file: UploadFile = File(...),
    session_id: str = Depends(resolve_session_id),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = await file.read()
    if len(content) > MAX_DOCUMENT_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds the 10 MB size limit.")

    try:
        safe_name, ext = validate_upload_file(
            file.filename or "",
            content,
            content_type=file.content_type,
            max_size=MAX_DOCUMENT_SIZE_BYTES,
        )
        file_type, segments = extract_structured_segments(safe_name, content)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse document: {e}")

    stored_filename = save_secure_document_file(
        current_user.id, file_type, content, storage_dir=DOCUMENT_STORAGE_DIR
    )
    file_hash = compute_file_hash(content)
    doc = Document(
        user_id=current_user.id,
        session_id=session_id,
        filename=safe_name,
        file_type=file_type,
        file_hash=file_hash,
        file_size=len(content),
        stored_filename=stored_filename,
        status="INDEXED",
    )
    db.add(doc)
    db.flush()

    chunks = chunk_segments(segments)
    for idx, ch in enumerate(chunks):
        db.add(
            DocumentChunk(
                document_id=doc.id,
                chunk_index=idx,
                text=ch["text"],
                page_number=ch.get("page_number"),
                section=ch.get("section"),
            )
        )

    try:
        db.commit()
    except Exception:
        db.rollback()
        delete_secure_document_file(stored_filename, storage_dir=DOCUMENT_STORAGE_DIR)
        raise HTTPException(
            status_code=409,
            detail=f"A document named '{safe_name}' already exists.",
        )
    db.refresh(doc)
    return doc


@router.post("/api/documents/{document_id}/summarize")
def summarize_document_api(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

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
    return {"document_id": doc.id, "summary": summary}


@router.post("/api/documents/{document_id}/key-points")
def key_points_document_api(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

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
    return {"document_id": doc.id, "key_points": key_points}


@router.post("/api/documents/ask-multi")
def ask_multi_documents_api(
    payload: DocumentMultiAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    docs = (
        db.query(Document)
        .filter(Document.id.in_(payload.document_ids), Document.user_id == current_user.id)
        .all()
    )
    if not docs or len(docs) != len(set(payload.document_ids)):
        raise HTTPException(status_code=404, detail="One or more selected documents were not found")

    docs_with_chunks = []
    for doc in docs:
        chunk_rows = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == doc.id)
            .order_by(DocumentChunk.chunk_index.asc())
            .all()
        )
        docs_with_chunks.append((doc.filename, chunk_rows))

    result = answer_multi_document_question(docs_with_chunks, payload.question)
    return {
        "document_ids": [d.id for d in docs],
        "question": payload.question,
        "answer": result["answer"],
        "references": result["references"],
    }


@router.post("/api/documents/{document_id}/ask")
def ask_document_api(
    document_id: int,
    payload: DocumentAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    chunk_rows = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .all()
    )
    result = answer_document_question_detailed(doc.filename, chunk_rows, payload.question)
    return {
        "document_id": doc.id,
        "question": payload.question,
        "answer": result["answer"],
        "references": result["references"],
    }


@router.delete("/api/documents/{document_id}")
def delete_document_api(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    stored_filename = doc.stored_filename
    db.delete(doc)
    db.commit()
    delete_secure_document_file(stored_filename, storage_dir=DOCUMENT_STORAGE_DIR)
    return {"success": True, "deleted_id": document_id}


# ============================================================
# 8. PROTECTED ANALYTICS & ACTIVITY HISTORY (User-Isolated)
# ============================================================

@router.get("/api/analytics/overview")
def analytics_overview_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")
    user_tasks = db.query(Task).filter(Task.user_id == current_user.id).all()
    user_reminders = db.query(Reminder).filter(Reminder.user_id == current_user.id).all()

    total_tasks = len(user_tasks)
    completed_tasks = sum(1 for t in user_tasks if t.status == "completed")
    in_progress_tasks = sum(1 for t in user_tasks if t.status == "in_progress")
    pending_tasks = sum(1 for t in user_tasks if t.status == "pending")
    overdue_tasks = sum(
        1
        for t in user_tasks
        if t.status != "completed" and t.due_date and t.due_date < today_str
    )
    upcoming_reminders = sum(1 for r in user_reminders if r.status == "pending")
    total_tool_runs = (
        db.query(ToolActivity).filter(ToolActivity.user_id == current_user.id).count()
    )
    total_memories = (
        db.query(Memory).filter(Memory.user_id == current_user.id, Memory.active == 1).count()
    )
    total_documents = (
        db.query(Document).filter(Document.user_id == current_user.id).count()
    )
    productivity_score = round((completed_tasks / total_tasks) * 100) if total_tasks > 0 else 0

    today_schedule = []
    for t in user_tasks:
        if t.due_date == today_str:
            today_schedule.append(
                {
                    "id": t.id,
                    "type": "task",
                    "title": t.title,
                    "time": t.due_time or "All day",
                    "priority": t.priority,
                    "status": t.status,
                }
            )
    for r in user_reminders:
        if r.reminder_date == today_str and r.status == "pending":
            today_schedule.append(
                {
                    "id": r.id,
                    "type": "reminder",
                    "title": r.title,
                    "time": r.reminder_time,
                    "priority": "medium",
                    "status": r.status,
                }
            )

    return {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "in_progress_tasks": in_progress_tasks,
        "pending_tasks": pending_tasks,
        "overdue_tasks": overdue_tasks,
        "upcoming_reminders": upcoming_reminders,
        "productivity_score": productivity_score,
        "total_tool_runs": total_tool_runs,
        "total_memories": total_memories,
        "total_documents": total_documents,
        "today_schedule": today_schedule,
    }


# ============================================================
# 8b. NOTIFICATIONS & CALENDAR (User-Isolated)
# ============================================================

def _sync_user_notifications(db: Session, user_id: int):
    now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
    today_str = now_ist.strftime("%Y-%m-%d")
    tomorrow_str = (now_ist.date() + timedelta(days=1)).isoformat()

    existing_keys = {
        row[0]
        for row in db.query(Notification.dedupe_key)
        .filter(Notification.user_id == user_id)
        .all()
    }

    # Overdue tasks
    overdue_tasks = (
        db.query(Task)
        .filter(
            Task.user_id == user_id,
            Task.status != "completed",
            Task.due_date.isnot(None),
            Task.due_date != "",
            Task.due_date < today_str,
        )
        .all()
    )
    for t in overdue_tasks:
        key = f"overdue_task:{t.id}:{t.due_date}"
        if key not in existing_keys:
            db.add(
                Notification(
                    user_id=user_id,
                    source_type="task",
                    source_id=t.id,
                    title=f"Overdue Task: {t.title}",
                    message=f"Task '{t.title}' was due on {t.due_date}.",
                    dedupe_key=key,
                )
            )
            existing_keys.add(key)

    # Upcoming / due reminders (today or tomorrow)
    upcoming_rems = (
        db.query(Reminder)
        .filter(
            Reminder.user_id == user_id,
            Reminder.status == "pending",
            Reminder.reminder_date <= tomorrow_str,
        )
        .all()
    )
    for r in upcoming_rems:
        key = f"reminder_due:{r.id}:{r.reminder_date}:{r.reminder_time}"
        if key not in existing_keys:
            label = "Overdue Reminder" if r.reminder_date < today_str else "Upcoming Reminder"
            db.add(
                Notification(
                    user_id=user_id,
                    source_type="reminder",
                    source_id=r.id,
                    title=f"{label}: {r.title}",
                    message=f"Scheduled for {r.reminder_date} at {r.reminder_time}.",
                    dedupe_key=key,
                )
            )
            existing_keys.add(key)

    db.commit()


@router.get("/api/notifications")
def list_notifications_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _sync_user_notifications(db, current_user.id)
    items = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id, Notification.is_dismissed.is_(False))
        .order_by(Notification.id.desc())
        .all()
    )
    unread_count = sum(1 for n in items if not n.is_read)
    return {
        "unread_count": unread_count,
        "notifications": [NotificationOut.model_validate(n) for n in items],
    }


@router.post("/api/notifications/{notification_id}/read")
def mark_notification_read_api(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"success": True, "id": notification_id}


@router.post("/api/notifications/read-all")
def mark_all_notifications_read_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_dismissed.is_(False),
    ).update({"is_read": True}, synchronize_session=False)
    db.commit()
    return {"success": True}


@router.delete("/api/notifications/{notification_id}")
def dismiss_notification_api(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_dismissed = True
    notif.is_read = True
    db.commit()
    return {"success": True, "dismissed_id": notification_id}


@router.get("/api/reminders/due")
def list_due_reminders_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    now_ist = datetime.now(ZoneInfo("Asia/Kolkata"))
    today_str = now_ist.strftime("%Y-%m-%d")
    now_time_str = now_ist.strftime("%H:%M")

    pending_rems = (
        db.query(Reminder)
        .filter(
            Reminder.user_id == current_user.id,
            Reminder.status == "pending",
            Reminder.reminder_date <= today_str,
        )
        .order_by(Reminder.reminder_date.asc(), Reminder.reminder_time.asc())
        .all()
    )

    due_items = []
    created_any = False
    for r in pending_rems:
        is_due = (r.reminder_date < today_str) or (
            r.reminder_date == today_str and (r.reminder_time or "00:00") <= now_time_str
        )
        if not is_due:
            continue

        key = f"reminder_due:{r.id}:{r.reminder_date}:{r.reminder_time}"
        notif = (
            db.query(Notification)
            .filter(Notification.user_id == current_user.id, Notification.dedupe_key == key)
            .first()
        )
        if not notif:
            label = "Overdue Reminder" if r.reminder_date < today_str else "Reminder Due"
            notif = Notification(
                user_id=current_user.id,
                source_type="reminder",
                source_id=r.id,
                title=f"{label}: {r.title}",
                message=f"Scheduled for {r.reminder_date} at {r.reminder_time}.",
                dedupe_key=key,
            )
            db.add(notif)
            db.flush()
            created_any = True

        if not notif.desktop_delivered and not notif.is_dismissed:
            due_items.append(
                {
                    "id": r.id,
                    "notification_id": notif.id,
                    "title": r.title,
                    "reminder_date": r.reminder_date,
                    "reminder_time": r.reminder_time,
                    "recurrence": r.recurrence or "none",
                    "occurrence_key": key,
                    "message": notif.message,
                }
            )

    if created_any:
        db.commit()

    return {"checked_at": now_ist.isoformat(), "due_reminders": due_items}


@router.post("/api/notifications/{notification_id}/desktop-delivered")
def mark_notification_desktop_delivered_api(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.desktop_delivered = True
    db.commit()
    return {"success": True, "id": notification_id, "desktop_delivered": True}


@router.get("/api/calendar")
def calendar_items_api(
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today_str = datetime.now(ZoneInfo("Asia/Kolkata")).strftime("%Y-%m-%d")

    t_query = db.query(Task).filter(
        Task.user_id == current_user.id,
        Task.due_date.isnot(None),
        Task.due_date != "",
    )
    r_query = db.query(Reminder).filter(Reminder.user_id == current_user.id)

    if start_date:
        t_query = t_query.filter(Task.due_date >= start_date)
        r_query = r_query.filter(Reminder.reminder_date >= start_date)
    if end_date:
        t_query = t_query.filter(Task.due_date <= end_date)
        r_query = r_query.filter(Reminder.reminder_date <= end_date)

    items = []
    for t in t_query.all():
        if t.status == "completed":
            v_status = "completed"
        elif t.due_date < today_str:
            v_status = "overdue"
        else:
            v_status = "upcoming"
        items.append(
            {
                "item_type": "task",
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "date": t.due_date,
                "time": t.due_time or "",
                "priority": t.priority,
                "category": t.category or "General",
                "status": t.status,
                "visual_status": v_status,
            }
        )

    for r in r_query.all():
        if r.status in ("completed", "dismissed"):
            v_status = r.status
        elif r.reminder_date < today_str:
            v_status = "overdue"
        else:
            v_status = "upcoming"
        items.append(
            {
                "item_type": "reminder",
                "id": r.id,
                "title": r.title,
                "date": r.reminder_date,
                "time": r.reminder_time,
                "recurrence": r.recurrence or "none",
                "recurrence_interval_days": r.recurrence_interval_days,
                "status": r.status,
                "visual_status": v_status,
            }
        )

    items.sort(key=lambda x: (x["date"], x["time"] or "99:99"))
    return {"items": items}


@router.get("/api/analytics/productivity")
def analytics_productivity_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    today = datetime.now(timezone.utc).date()
    days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    tasks = db.query(Task).filter(Task.user_id == current_user.id).all()
    activities = db.query(ToolActivity).filter(ToolActivity.user_id == current_user.id).all()

    series = []
    for d in days:
        d_str = d.isoformat()
        completed_on_day = sum(
            1 for t in tasks if t.completed_at and t.completed_at.date().isoformat() == d_str
        )
        ai_on_day = sum(
            1 for a in activities if a.timestamp and a.timestamp[:10] == d_str
        )
        score = min(100, completed_on_day * 20 + ai_on_day * 10)
        series.append(
            {
                "day": d.strftime("%a"),
                "date": d_str,
                "completed": completed_on_day,
                "aiQueries": ai_on_day,
                "productivity": score,
            }
        )

    return {"series": series}


@router.get("/api/analytics/dashboard")
def analytics_dashboard_api(
    range_key: str = Query(default="7d", alias="range"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.analytics.dashboard_service import get_combined_analytics_dashboard

    try:
        return get_combined_analytics_dashboard(
            db, current_user.id, range_key=range_key, start_date=start_date, end_date=end_date
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/analytics/tasks")
def analytics_tasks_api(
    range_key: str = Query(default="7d", alias="range"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.analytics.dashboard_service import get_productivity_analytics, resolve_date_range

    try:
        _, _, s_str, e_str, days_list = resolve_date_range(range_key, start_date, end_date)
        return get_productivity_analytics(db, current_user.id, s_str, e_str, days_list)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/analytics/reminders")
def analytics_reminders_api(
    range_key: str = Query(default="7d", alias="range"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.analytics.dashboard_service import get_productivity_analytics, resolve_date_range

    try:
        _, _, s_str, e_str, days_list = resolve_date_range(range_key, start_date, end_date)
        return get_productivity_analytics(db, current_user.id, s_str, e_str, days_list)["reminders"]
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/analytics/ai")
def analytics_ai_api(
    range_key: str = Query(default="7d", alias="range"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.analytics.dashboard_service import get_ai_analytics, resolve_date_range

    try:
        _, _, s_str, e_str, days_list = resolve_date_range(range_key, start_date, end_date)
        return get_ai_analytics(db, current_user.id, s_str, e_str, days_list)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/analytics/documents")
def analytics_documents_api(
    range_key: str = Query(default="7d", alias="range"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.analytics.dashboard_service import get_document_analytics, resolve_date_range

    try:
        _, _, s_str, e_str, days_list = resolve_date_range(range_key, start_date, end_date)
        return get_document_analytics(db, current_user.id, s_str, e_str, days_list)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/analytics/pc")
def analytics_pc_api(
    range_key: str = Query(default="7d", alias="range"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from app.analytics.dashboard_service import get_pc_performance_analytics, resolve_date_range

    try:
        s_dt, e_dt, _, _, _ = resolve_date_range(range_key, start_date, end_date)
        return get_pc_performance_analytics(db, current_user.id, s_dt, e_dt)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/api/activity", response_model=List[ToolActivityOut])
def list_activity_api(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(ToolActivity).filter(ToolActivity.user_id == current_user.id)
    if status_filter and status_filter != "all":
        query = query.filter(ToolActivity.status == status_filter)
    if search:
        query = query.filter(ToolActivity.tool_name.ilike(f"%{search.strip()}%"))
    return query.order_by(ToolActivity.id.desc()).offset(offset).limit(limit).all()


# ============================================================
# 9. PROTECTED USER PREFERENCES (User-Isolated)
# ============================================================

def _get_or_create_preferences(db: Session, user: User) -> UserPreference:
    pref = db.query(UserPreference).filter(UserPreference.user_id == user.id).first()
    if not pref:
        pref = UserPreference(
            user_id=user.id,
            session_id=f"user-{user.id}",
            display_name=user.display_name,
            email=user.email,
            role=user.role,
        )
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


@router.get("/api/preferences", response_model=UserPreferenceOut)
def get_preferences_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _get_or_create_preferences(db, current_user)


@router.put("/api/preferences", response_model=UserPreferenceOut)
def update_preferences_api(
    payload: UserPreferenceUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pref = _get_or_create_preferences(db, current_user)
    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(pref, field, val)
    if payload.display_name is not None:
        current_user.display_name = payload.display_name
    if payload.role is not None:
        current_user.role = payload.role
    db.commit()
    db.refresh(pref)
    return pref


# ============================================================
# 11. PROTECTED LOCAL PC AGENT & MONITORING (User-Isolated)
# ============================================================

PC_HISTORY_RETENTION_LIMIT = 60


def _log_pc_activity(
    db: Session,
    user_id: int,
    tool_name: str,
    arguments_summary: str,
    status_str: str,
    error: Optional[str] = None,
) -> None:
    db.add(
        ToolActivity(
            user_id=user_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
            session_id=f"user-{user_id}",
            source="pc_monitor",
            tool_name=tool_name,
            arguments=arguments_summary[:200],
            status=status_str,
            duration_ms=0,
            error=error[:300] if error else None,
        )
    )
    db.commit()


@router.get("/api/pc/status")
def pc_agent_status_api(
    current_user: User = Depends(get_current_user),
):
    from local_agent.server import local_agent_manager

    return local_agent_manager.status(current_user.id)


@router.post("/api/pc/agent/connect")
def pc_agent_connect_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from local_agent.server import local_agent_manager

    try:
        st = local_agent_manager.connect(current_user.id)
        _log_pc_activity(db, current_user.id, "pc_agent_connect", "127.0.0.1", "SUCCESS")
        return st
    except Exception as exc:
        _log_pc_activity(db, current_user.id, "pc_agent_connect", "127.0.0.1", "ERROR", str(exc))
        raise HTTPException(status_code=503, detail=f"Unable to connect local PC agent: {exc}")


@router.post("/api/pc/agent/disconnect")
def pc_agent_disconnect_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from local_agent.server import local_agent_manager

    st = local_agent_manager.disconnect(current_user.id)
    _log_pc_activity(db, current_user.id, "pc_agent_disconnect", "127.0.0.1", "SUCCESS")
    return st


@router.get("/api/pc/metrics")
def pc_metrics_api(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from local_agent.server import local_agent_manager

    if not local_agent_manager.is_connected(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local PC agent is disconnected. Connect the local agent to stream live telemetry.",
        )

    try:
        metrics = local_agent_manager.fetch_metrics(current_user.id)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Local PC agent unavailable: {exc}",
        )

    snap = PCMetricSnapshot(
        user_id=current_user.id,
        cpu_percent=metrics["cpu"]["percent"],
        ram_percent=metrics["memory"]["percent"],
        disk_percent=metrics["disk"]["percent"],
        battery_percent=metrics["battery"]["percent"] if metrics["battery"]["available"] else None,
        network_connected=bool(metrics["network"]["connected"]),
        uptime_seconds=metrics["uptime"]["seconds"],
    )
    db.add(snap)
    db.commit()

    # Enforce per-user retention limit
    excess_ids = [
        row.id
        for row in db.query(PCMetricSnapshot.id)
        .filter(PCMetricSnapshot.user_id == current_user.id)
        .order_by(PCMetricSnapshot.id.desc())
        .offset(PC_HISTORY_RETENTION_LIMIT)
        .all()
    ]
    if excess_ids:
        db.query(PCMetricSnapshot).filter(PCMetricSnapshot.id.in_(excess_ids)).delete(
            synchronize_session=False
        )
        db.commit()

    history_rows = (
        db.query(PCMetricSnapshot)
        .filter(PCMetricSnapshot.user_id == current_user.id)
        .order_by(PCMetricSnapshot.id.desc())
        .limit(24)
        .all()
    )
    history = [
        {
            "id": h.id,
            "cpu_percent": h.cpu_percent,
            "ram_percent": h.ram_percent,
            "disk_percent": h.disk_percent,
            "battery_percent": h.battery_percent,
            "network_connected": h.network_connected,
            "recorded_at": h.recorded_at.isoformat(),
        }
        for h in reversed(history_rows)
    ]

    return {
        "agent": local_agent_manager.status(current_user.id),
        "metrics": metrics,
        "history": history,
    }


@router.get("/api/pc/processes")
def pc_processes_api(
    search: str = Query(default=""),
    sort_by: str = Query(default="cpu"),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
):
    from local_agent.server import local_agent_manager

    if not local_agent_manager.is_connected(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local PC agent is disconnected.",
        )

    try:
        return local_agent_manager.fetch_processes(
            current_user.id, search=search, sort_by=sort_by, limit=limit
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to fetch running processes: {exc}",
        )


@router.post("/api/pc/actions/execute")
def pc_execute_action_api(
    payload: PCActionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from local_agent.actions import ALLOWED_ACTIONS
    from local_agent.server import local_agent_manager

    action = payload.action.strip().lower()
    if action not in ALLOWED_ACTIONS:
        _log_pc_activity(db, current_user.id, f"pc_action:{action}", str(payload.params), "REJECTED", "Action not allowlisted")
        raise HTTPException(
            status_code=400,
            detail=f"Action '{payload.action}' is not supported. Allowed actions: {', '.join(sorted(ALLOWED_ACTIONS))}.",
        )

    if action in ("open_app", "open_url", "open_folder") and not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Explicit user confirmation is required before executing this local action.",
        )

    if not local_agent_manager.is_connected(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local PC agent is disconnected.",
        )

    try:
        res = local_agent_manager.execute_action(current_user.id, action, payload.params)
        _log_pc_activity(db, current_user.id, f"pc_action:{action}", str(payload.params), "SUCCESS")
        return res
    except ValueError as exc:
        _log_pc_activity(db, current_user.id, f"pc_action:{action}", str(payload.params), "ERROR", str(exc))
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        _log_pc_activity(db, current_user.id, f"pc_action:{action}", str(payload.params), "ERROR", str(exc))
        raise HTTPException(status_code=503, detail=f"Local PC agent error: {exc}")


@router.post("/api/pc/processes/terminate")
def pc_terminate_process_api(
    payload: PCProcessTerminateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    from local_agent.server import local_agent_manager

    if not payload.confirm:
        raise HTTPException(
            status_code=400,
            detail="Explicit confirmation is required before terminating a process.",
        )

    if not local_agent_manager.is_connected(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local PC agent is disconnected.",
        )

    try:
        res = local_agent_manager.terminate_process(
            current_user.id, payload.pid, payload.process_name, payload.confirm
        )
        _log_pc_activity(
            db,
            current_user.id,
            "pc_process_terminate",
            f"pid={payload.pid}, name={payload.process_name}",
            "SUCCESS",
        )
        return res
    except ValueError as exc:
        _log_pc_activity(
            db,
            current_user.id,
            "pc_process_terminate",
            f"pid={payload.pid}, name={payload.process_name}",
            "REJECTED",
            str(exc),
        )
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        _log_pc_activity(
            db,
            current_user.id,
            "pc_process_terminate",
            f"pid={payload.pid}, name={payload.process_name}",
            "ERROR",
            str(exc),
        )
        raise HTTPException(status_code=503, detail=f"Local PC agent error: {exc}")
