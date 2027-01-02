import datetime as dt
import decimal
import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Visibility = Literal["private", "household"]
TaskStatus = Literal["open", "done", "archived"]
BinaryFlag = Literal[0, 1]
EisenhowerQuadrant = Literal["Q1", "Q2", "Q3", "Q4"]
HabitKind = Literal["positive", "avoid"]
HabitTargetType = Literal["boolean", "numeric"]
HabitLogStatus = Literal["done", "skipped", "missed"]
IntegrationProvider = Literal["skylight", "google_calendar", "google_tasks", "microsoft_todo"]
IntegrationAuthState = Literal["ok", "needs_reauth", "disabled"]
AIProviderName = Literal["gemini", "anthropic", "openai"]


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: dt.datetime


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str


class AuthMeResponse(BaseModel):
    user: UserResponse
    household_id: uuid.UUID
    household_name: str
    role: str


class HouseholdMemberResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    display_name: str
    role: str
    joined_at: dt.datetime


class HouseholdMemberCreate(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=256)
    role: Literal["owner", "member"] = "member"


class HealthResponse(BaseModel):
    status: str


class ListCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    colour: str | None = None
    visibility: Visibility = "household"


class ListUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    colour: str | None = None
    visibility: Visibility | None = None


class ListResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    household_id: uuid.UUID
    owner_id: uuid.UUID
    visibility: Visibility
    name: str
    colour: str | None


class TagCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class TagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    household_id: uuid.UUID
    name: str


class TaskRepeatRule(BaseModel):
    freq: Literal["daily", "weekly", "weekdays"]
    days: list[int] = Field(default_factory=list)


class TaskCreate(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    notes: str = ""
    list_id: uuid.UUID | None = None
    assignee_id: uuid.UUID | None = None
    visibility: Visibility = "household"
    urgency: BinaryFlag = 0
    importance: BinaryFlag = 0
    status: TaskStatus = "open"
    due_date: dt.date | None = None
    due_time: dt.time | None = None
    repeat_rule: TaskRepeatRule | None = None
    tag_ids: list[uuid.UUID] = Field(default_factory=list)


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=500)
    notes: str | None = None
    list_id: uuid.UUID | None = None
    assignee_id: uuid.UUID | None = None
    visibility: Visibility | None = None
    urgency: BinaryFlag | None = None
    importance: BinaryFlag | None = None
    status: TaskStatus | None = None
    due_date: dt.date | None = None
    due_time: dt.time | None = None
    repeat_rule: TaskRepeatRule | None = None
    tag_ids: list[uuid.UUID] | None = None


class TaskResponse(BaseModel):
    id: uuid.UUID
    household_id: uuid.UUID
    owner_id: uuid.UUID
    assignee_id: uuid.UUID | None
    list_id: uuid.UUID | None
    visibility: Visibility
    title: str
    notes: str
    urgency: int
    importance: int
    status: TaskStatus
    due_date: dt.date | None
    due_time: dt.time | None = None
    repeat_rule: TaskRepeatRule | None = None
    payload_hash: str
    eisenhower_quadrant: EisenhowerQuadrant
    priority_score: int
    is_actionable: bool
    updated_at: dt.datetime
    tag_ids: list[uuid.UUID] = Field(default_factory=list)


class MatrixResponse(BaseModel):
    Q1: list[TaskResponse] = Field(default_factory=list)
    Q2: list[TaskResponse] = Field(default_factory=list)
    Q3: list[TaskResponse] = Field(default_factory=list)
    Q4: list[TaskResponse] = Field(default_factory=list)


class HabitCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    visibility: Visibility = "private"
    kind: HabitKind = "positive"
    target_type: HabitTargetType = "boolean"
    target_value: decimal.Decimal | None = None
    frequency_config: dict[str, Any] = Field(default_factory=lambda: {"type": "daily"})


class HabitUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    visibility: Visibility | None = None
    kind: HabitKind | None = None
    target_type: HabitTargetType | None = None
    target_value: decimal.Decimal | None = None
    frequency_config: dict[str, Any] | None = None


class HabitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    household_id: uuid.UUID
    owner_id: uuid.UUID
    visibility: Visibility
    name: str
    kind: HabitKind
    target_type: HabitTargetType
    target_value: decimal.Decimal | None
    frequency_config: dict[str, Any]


class HabitLogUpsert(BaseModel):
    log_date: dt.date
    status: HabitLogStatus
    value: decimal.Decimal = decimal.Decimal("1")


class HabitLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    household_id: uuid.UUID
    habit_id: uuid.UUID
    log_date: dt.date
    value: decimal.Decimal
    status: HabitLogStatus


class HabitHeatmapEntry(BaseModel):
    date: dt.date
    status: HabitLogStatus
    value: decimal.Decimal


class HabitStatsResponse(BaseModel):
    habit_id: uuid.UUID
    current_streak: int
    longest_streak: int
    total_done: int
    total_skipped: int
    total_missed: int
    completion_rate: float
    heatmap: list[HabitHeatmapEntry]


class ImportSummaryResponse(BaseModel):
    dry_run: bool
    total_rows: int
    created_tasks: int
    skipped_tasks: int
    created_lists: int
    created_tags: int
    lists_preview: list[str]
    tags_preview: list[str]


class IntegrationResponse(BaseModel):
    id: uuid.UUID
    household_id: uuid.UUID
    provider: IntegrationProvider
    config_json: dict[str, Any]
    enabled: bool
    auth_state: IntegrationAuthState
    has_secret_ref: bool


class IntegrationUpdate(BaseModel):
    enabled: bool | None = None
    config_json: dict[str, Any] | None = None


class SyncAcceptedResponse(BaseModel):
    connection_id: uuid.UUID
    status: Literal["accepted"] = "accepted"
    pending_outbox_count: int


class SkylightProfileResponse(BaseModel):
    id: str
    label: str
    color: str = ""


class RemoteTaskListResponse(BaseModel):
    id: str
    title: str


class CalendarEventResponse(BaseModel):
    id: str
    summary: str
    description: str = ""
    location: str = ""
    start: str
    end: str
    all_day: bool
    html_link: str = ""
    calendar_id: str = ""
    calendar_name: str = ""
    calendar_color: str = ""


class CalendarInfoResponse(BaseModel):
    id: str
    summary: str
    background_color: str = ""
    primary: bool = False
    selected: bool = False


class CalendarSelectionUpdate(BaseModel):
    calendar_ids: list[str]


class PushConfigResponse(BaseModel):
    enabled: bool
    vapid_public_key: str = ""


class PushSubscriptionKeys(BaseModel):
    p256dh: str = Field(min_length=1)
    auth: str = Field(min_length=1)


class PushSubscriptionCreate(BaseModel):
    endpoint: str = Field(min_length=1, max_length=2000)
    keys: PushSubscriptionKeys
    user_agent: str = ""


class PushSubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    endpoint: str
    user_agent: str
    created_at: dt.datetime


class TimeTrackerCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    visibility: Visibility = "private"
    colour: str | None = None
    unit: str = Field(default="h", min_length=1, max_length=16)


class TimeTrackerUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    visibility: Visibility | None = None
    colour: str | None = None
    unit: str | None = Field(default=None, min_length=1, max_length=16)


class TimeTrackerResponse(BaseModel):
    id: uuid.UUID
    household_id: uuid.UUID
    owner_id: uuid.UUID
    visibility: Visibility
    name: str
    colour: str | None
    unit: str
    month_total: float = 0.0
    created_at: dt.datetime


class TimeEntryUpsert(BaseModel):
    hours: float = Field(ge=0)
    note: str = ""


class TimeEntryResponse(BaseModel):
    id: uuid.UUID
    household_id: uuid.UUID
    tracker_id: uuid.UUID
    entry_date: dt.date
    hours: float
    note: str


class TimeEntryBulkRequest(BaseModel):
    start_date: dt.date
    end_date: dt.date
    hours: float = Field(ge=0)
    note: str = ""
    skip_weekends: bool = True


class TimeEntryBulkResponse(BaseModel):
    updated_days: int


class TimeEntryImportItem(BaseModel):
    date: dt.date
    hours: float = Field(ge=0)
    note: str | None = None


class TimeEntryImportResponse(BaseModel):
    imported_count: int


class AISettingUpsert(BaseModel):
    api_key: str | None = Field(default=None, min_length=1, max_length=500)
    model: str | None = Field(default=None, max_length=200)
    share_with_household: bool | None = None
    enabled: bool | None = None


class AISettingResponse(BaseModel):
    provider: AIProviderName
    model: str
    default_model: str
    has_api_key: bool
    api_key_hint: str
    share_with_household: bool
    is_shared_from_household: bool = False
    enabled: bool


class AISettingsListResponse(BaseModel):
    encryption_configured: bool
    providers: list[AISettingResponse]


class AISettingTestResponse(BaseModel):
    ok: bool
    provider: AIProviderName
    model: str
    message: str


class AIActionReceipt(BaseModel):
    action: Literal["create_task", "create_habit", "log_time"]
    summary: str
    entity_id: uuid.UUID
    tracker_id: uuid.UUID | None = None
    entry_date: dt.date | None = None
    previous_hours: float | None = None
    previous_note: str | None = None
    created_new: bool = True


class AICaptureMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(min_length=1, max_length=2000)


class AICaptureRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    provider: AIProviderName | None = None
    history: list[AICaptureMessage] = Field(default_factory=list, max_length=6)


class AICaptureResponse(BaseModel):
    provider: AIProviderName
    model: str
    reply: str
    actions: list[AIActionReceipt] = Field(default_factory=list)
    needs_clarification: bool = False
