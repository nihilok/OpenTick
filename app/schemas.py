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


class HealthResponse(BaseModel):
    status: str


class ListCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    colour: str | None = None
    visibility: Visibility = "household"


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
