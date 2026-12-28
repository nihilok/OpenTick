import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Visibility = Literal["private", "household"]
TaskStatus = Literal["open", "done", "archived"]
BinaryFlag = Literal[0, 1]
EisenhowerQuadrant = Literal["Q1", "Q2", "Q3", "Q4"]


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
