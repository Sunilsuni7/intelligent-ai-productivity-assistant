from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    source: str = "text"
    session_id: str = "default"


class ChatSessionCreate(BaseModel):
    id: str = Field(..., min_length=1, max_length=120)
    title: str = Field(default="New Conversation", min_length=1, max_length=255)


class ChatSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: str
    user_message: str
    assistant_response: str
    created_at: datetime


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    status: Literal["pending", "in_progress", "completed"] = "pending"
    category: Optional[str] = Field(default="General", max_length=80)
    due_date: Optional[str] = None
    due_time: Optional[str] = None
    session_id: str = "default"


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    priority: Optional[Literal["low", "medium", "high", "urgent"]] = None
    status: Optional[Literal["pending", "in_progress", "completed"]] = None
    category: Optional[str] = Field(default=None, max_length=80)
    due_date: Optional[str] = None
    due_time: Optional[str] = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: str
    title: str
    description: Optional[str] = None
    status: str
    priority: str
    category: Optional[str] = "General"
    due_date: Optional[str] = None
    due_time: Optional[str] = None
    created_at: datetime
    completed_at: Optional[datetime] = None


class ReminderCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    reminder_date: str = Field(..., min_length=1)
    reminder_time: str = Field(..., min_length=1)
    recurrence: Literal["none", "daily", "weekly", "monthly", "custom"] = "none"
    recurrence_interval_days: Optional[int] = Field(default=None, ge=1, le=365)
    session_id: str = "default"


class ReminderUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    reminder_date: Optional[str] = None
    reminder_time: Optional[str] = None
    recurrence: Optional[Literal["none", "daily", "weekly", "monthly", "custom"]] = None
    recurrence_interval_days: Optional[int] = Field(default=None, ge=1, le=365)
    status: Optional[Literal["pending", "completed", "dismissed"]] = None


class ReminderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: str
    title: str
    reminder_date: str
    reminder_time: str
    recurrence: Optional[str] = "none"
    recurrence_interval_days: Optional[int] = None
    status: str
    created_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source_type: str
    source_id: int
    title: str
    message: str
    is_read: bool
    is_dismissed: bool
    desktop_delivered: bool = False
    created_at: datetime


class MemoryCreate(BaseModel):
    content: str = Field(..., min_length=1)
    category: str = Field(default="preference", max_length=80)
    importance: Literal["low", "medium", "high"] = "medium"
    session_id: str = "default"


class MemoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: str
    content: str
    category: Optional[str] = "preference"
    importance: str
    created_at: datetime
    active: int


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    session_id: str
    filename: str
    file_type: str
    file_size: Optional[int] = None
    summary: Optional[str] = None
    key_points: Optional[str] = None
    indexed_at: datetime
    status: str


class DocumentAskRequest(BaseModel):
    question: str = Field(..., min_length=1)


class DocumentMultiAskRequest(BaseModel):
    document_ids: List[int] = Field(..., min_length=1)
    question: str = Field(..., min_length=1)


class UserPreferenceUpdate(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    email: Optional[str] = Field(default=None, min_length=3, max_length=255)
    role: Optional[str] = Field(default=None, min_length=1, max_length=80)
    compact_mode: Optional[bool] = None
    animations_enabled: Optional[bool] = None
    voice_input_enabled: Optional[bool] = None
    voice_output_enabled: Optional[bool] = None
    speech_rate: Optional[float] = Field(default=None, ge=0.5, le=2.0)
    confirm_sensitive_actions: Optional[bool] = None
    reminder_notifications: Optional[bool] = None
    activity_alerts: Optional[bool] = None


class UserPreferenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    session_id: str
    display_name: str
    email: str
    role: str
    compact_mode: bool
    animations_enabled: bool
    voice_input_enabled: bool
    voice_output_enabled: bool
    speech_rate: float
    confirm_sensitive_actions: bool
    reminder_notifications: bool
    activity_alerts: bool
    updated_at: datetime


class ToolActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    timestamp: Optional[str] = None
    session_id: str
    source: Optional[str] = None
    tool_name: str
    arguments: Optional[str] = None
    status: str
    duration_ms: Optional[int] = None
    error: Optional[str] = None


class PCActionRequest(BaseModel):
    action: str = Field(..., min_length=1)
    params: dict = Field(default_factory=dict)
    confirm: bool = False


class PCProcessTerminateRequest(BaseModel):
    pid: int = Field(..., gt=4)
    process_name: str = Field(..., min_length=1)
    confirm: bool = False
