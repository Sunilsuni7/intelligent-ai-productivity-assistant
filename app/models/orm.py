from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    display_name = Column(String(120), nullable=False, default="Workspace User")
    hashed_password = Column(String(255), nullable=True)
    role = Column(String(80), nullable=False, default="Productivity Owner")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    sessions = relationship("ChatSession", back_populates="user", cascade="all, delete-orphan")
    preferences = relationship("UserPreference", back_populates="user", uselist=False, cascade="all, delete-orphan")
    devices = relationship("DeviceConnection", back_populates="user", cascade="all, delete-orphan")


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    jti = Column(String(120), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    expires_at = Column(DateTime, nullable=True)
    revoked_at = Column(DateTime, nullable=False, default=utcnow)


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String(120), primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    title = Column(String(255), nullable=False, default="New Conversation")
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="sessions")


class ChatMessage(Base):
    __tablename__ = "chat_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    user_message = Column(Text, nullable=False)
    assistant_response = Column(Text, nullable=False)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(40), nullable=False, default="pending")
    priority = Column(String(40), nullable=False, default="medium")
    category = Column(String(80), nullable=True, default="General")
    due_date = Column(String(40), nullable=True)
    due_time = Column(String(20), nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    completed_at = Column(DateTime, nullable=True)


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    title = Column(String(255), nullable=False)
    reminder_date = Column(String(40), nullable=False)
    reminder_time = Column(String(40), nullable=False)
    recurrence = Column(String(40), nullable=True, default="none")
    recurrence_interval_days = Column(Integer, nullable=True)
    status = Column(String(40), nullable=False, default="pending")
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    filename = Column(String(255), nullable=False)
    file_type = Column(String(40), nullable=False)
    file_hash = Column(String(128), nullable=False)
    file_size = Column(Integer, nullable=True)
    stored_filename = Column(String(255), nullable=True)
    summary = Column(Text, nullable=True)
    key_points = Column(Text, nullable=True)
    indexed_at = Column(DateTime, nullable=False, default=utcnow)
    status = Column(String(40), nullable=False, default="INDEXED")

    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    chunk_index = Column(Integer, nullable=False)
    text = Column(Text, nullable=False)
    page_number = Column(Integer, nullable=True)
    section = Column(String(255), nullable=True)

    document = relationship("Document", back_populates="chunks")


class Memory(Base):
    __tablename__ = "memories"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    content = Column(Text, nullable=False)
    category = Column(String(80), nullable=True, default="preference")
    source = Column(String(80), nullable=False, default="explicit")
    importance = Column(String(40), nullable=False, default="medium")
    confidence = Column(Float, nullable=False, default=1.0)
    created_at = Column(DateTime, nullable=False, default=utcnow)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    last_used_at = Column(DateTime, nullable=True)
    active = Column(Integer, nullable=False, default=1)


class ToolActivity(Base):
    __tablename__ = "tool_activity"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    timestamp = Column(String(40), nullable=True)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    source = Column(String(40), nullable=True)
    tool_name = Column(String(120), nullable=False)
    arguments = Column(Text, nullable=True)
    status = Column(String(40), nullable=False)
    duration_ms = Column(Integer, nullable=True)
    error = Column(Text, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    timestamp = Column(String(40), nullable=True)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    action = Column(String(120), nullable=True)
    tool_name = Column(String(120), nullable=True)
    risk_level = Column(String(40), nullable=True)
    result = Column(String(60), nullable=True)
    reason = Column(Text, nullable=True)
    arguments = Column(Text, nullable=True)


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=True)
    display_name = Column(String(120), nullable=False, default="Workspace User")
    email = Column(String(255), nullable=False, default="user@assistant.local")
    role = Column(String(80), nullable=False, default="Productivity Owner")
    compact_mode = Column(Boolean, nullable=False, default=False)
    animations_enabled = Column(Boolean, nullable=False, default=True)
    voice_input_enabled = Column(Boolean, nullable=False, default=True)
    voice_output_enabled = Column(Boolean, nullable=False, default=False)
    speech_rate = Column(Float, nullable=False, default=1.0)
    confirm_sensitive_actions = Column(Boolean, nullable=False, default=True)
    reminder_notifications = Column(Boolean, nullable=False, default=True)
    activity_alerts = Column(Boolean, nullable=False, default=True)
    updated_at = Column(DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="preferences")


class DeviceConnection(Base):
    __tablename__ = "device_connections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    session_id = Column(String(120), nullable=False, default="default", index=True)
    device_name = Column(String(120), nullable=False)
    os_name = Column(String(80), nullable=True)
    status = Column(String(40), nullable=False, default="disconnected")
    last_seen_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)

    user = relationship("User", back_populates="devices")


class PendingConfirmation(Base):
    __tablename__ = "pending_confirmations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    session_id = Column(String(120), unique=True, nullable=False, index=True)
    tool_name = Column(String(120), nullable=False)
    arguments_json = Column(Text, nullable=False)
    prompt = Column(Text, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    source_type = Column(String(40), nullable=False)
    source_id = Column(Integer, nullable=False)
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    dedupe_key = Column(String(180), nullable=False, index=True)
    is_read = Column(Boolean, nullable=False, default=False)
    is_dismissed = Column(Boolean, nullable=False, default=False)
    desktop_delivered = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=utcnow)


class PCMetricSnapshot(Base):
    __tablename__ = "pc_metric_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    cpu_percent = Column(Float, nullable=True)
    ram_percent = Column(Float, nullable=True)
    disk_percent = Column(Float, nullable=True)
    battery_percent = Column(Float, nullable=True)
    network_connected = Column(Boolean, nullable=False, default=False)
    uptime_seconds = Column(Integer, nullable=True)
    recorded_at = Column(DateTime, nullable=False, default=utcnow, index=True)
