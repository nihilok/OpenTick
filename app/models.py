import datetime as dt
import decimal
import uuid
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def _new_uuid7() -> uuid.UUID:
    return uuid.uuid7()


class Household(Base):
    __tablename__ = "households"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    timezone: Mapped[str] = mapped_column(
        Text, nullable=False, default="Europe/London", server_default="Europe/London"
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    display_name: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )


class HouseholdMember(Base):
    __tablename__ = "household_members"
    __table_args__ = (CheckConstraint("role IN ('owner', 'member')", name="ck_hh_member_role"),)

    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(
        Text, nullable=False, default="member", server_default="member"
    )
    joined_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )


class SessionToken(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    token_hash: Mapped[bytes] = mapped_column(LargeBinary, unique=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )


class TaskList(Base):
    __tablename__ = "lists"
    __table_args__ = (
        CheckConstraint("visibility IN ('private', 'household')", name="ck_lists_visibility"),
        UniqueConstraint("household_id", "name", name="uq_lists_hh_name"),
        UniqueConstraint("household_id", "id", name="uq_lists_hh_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    visibility: Mapped[str] = mapped_column(
        Text, nullable=False, default="household", server_default="household"
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    colour: Mapped[str | None] = mapped_column(Text, nullable=True)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint("visibility IN ('private', 'household')", name="ck_tasks_visibility"),
        CheckConstraint("urgency IN (0, 1)", name="ck_tasks_urgency"),
        CheckConstraint("importance IN (0, 1)", name="ck_tasks_importance"),
        CheckConstraint("status IN ('open', 'done', 'archived')", name="ck_tasks_status"),
        UniqueConstraint("household_id", "id", name="uq_tasks_hh_id"),
        ForeignKeyConstraint(
            ["household_id", "list_id"],
            ["lists.household_id", "lists.id"],
            ondelete="SET NULL",
            name="fk_tasks_hh_list",
        ),
        Index("idx_tasks_hh_vis", "household_id", "visibility", "owner_id"),
        Index(
            "idx_tasks_matrix",
            "household_id",
            "eisenhower_quadrant",
            postgresql_where=text("status = 'open'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    list_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    visibility: Mapped[str] = mapped_column(
        Text, nullable=False, default="household", server_default="household"
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    urgency: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0"
    )
    importance: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, default=0, server_default="0"
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, default="open", server_default="open")
    due_date: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    due_time: Mapped[dt.time | None] = mapped_column(Time, nullable=True)
    repeat_rule: Mapped[dict[str, Any] | None] = mapped_column(JSONVariant, nullable=True)
    notified_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payload_hash: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    eisenhower_quadrant: Mapped[str] = mapped_column(
        String(2),
        Computed(
            "CASE "
            "WHEN urgency = 1 AND importance = 1 THEN 'Q1' "
            "WHEN urgency = 0 AND importance = 1 THEN 'Q2' "
            "WHEN urgency = 1 AND importance = 0 THEN 'Q3' "
            "ELSE 'Q4' END",
            persisted=True,
        ),
    )
    priority_score: Mapped[int] = mapped_column(
        Integer,
        Computed("urgency * 2 + importance", persisted=False),
    )
    is_actionable: Mapped[bool] = mapped_column(
        Boolean,
        Computed("status <> 'done' AND due_date IS NOT NULL", persisted=False),
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )


class Tag(Base):
    __tablename__ = "tags"
    __table_args__ = (
        UniqueConstraint("household_id", "name", name="uq_tags_hh_name"),
        UniqueConstraint("household_id", "id", name="uq_tags_hh_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)


class TaskTag(Base):
    __tablename__ = "task_tags"
    __table_args__ = (
        ForeignKeyConstraint(
            ["household_id", "task_id"],
            ["tasks.household_id", "tasks.id"],
            ondelete="CASCADE",
            name="fk_task_tags_hh_task",
        ),
        ForeignKeyConstraint(
            ["household_id", "tag_id"],
            ["tags.household_id", "tags.id"],
            ondelete="CASCADE",
            name="fk_task_tags_hh_tag",
        ),
    )

    household_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    task_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    tag_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)


class Habit(Base):
    __tablename__ = "habits"
    __table_args__ = (
        CheckConstraint("visibility IN ('private', 'household')", name="ck_habits_visibility"),
        CheckConstraint("kind IN ('positive', 'avoid')", name="ck_habits_kind"),
        CheckConstraint("target_type IN ('boolean', 'numeric')", name="ck_habits_target_type"),
        UniqueConstraint("household_id", "id", name="uq_habits_hh_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), nullable=False)
    visibility: Mapped[str] = mapped_column(
        Text, nullable=False, default="private", server_default="private"
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(
        Text, nullable=False, default="positive", server_default="positive"
    )
    target_type: Mapped[str] = mapped_column(
        Text, nullable=False, default="boolean", server_default="boolean"
    )
    target_value: Mapped[decimal.Decimal | None] = mapped_column(Numeric, nullable=True)
    frequency_config: Mapped[dict[str, Any]] = mapped_column(
        JSONVariant, nullable=False, default=lambda: {"type": "daily"}
    )


class HabitLog(Base):
    __tablename__ = "habit_logs"
    __table_args__ = (
        CheckConstraint("status IN ('done', 'skipped', 'missed')", name="ck_habit_logs_status"),
        UniqueConstraint(
            "household_id", "habit_id", "log_date", name="uq_habit_logs_hh_habit_date"
        ),
        ForeignKeyConstraint(
            ["household_id", "habit_id"],
            ["habits.household_id", "habits.id"],
            ondelete="CASCADE",
            name="fk_habit_logs_hh_habit",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    habit_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    log_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    value: Mapped[decimal.Decimal] = mapped_column(
        Numeric, nullable=False, default=decimal.Decimal("1"), server_default="1"
    )
    status: Mapped[str] = mapped_column(Text, nullable=False)


class IntegrationConnection(Base):
    __tablename__ = "integration_connections"
    __table_args__ = (
        CheckConstraint(
            "provider IN ('skylight', 'google_calendar', 'google_tasks', 'microsoft_todo')",
            name="ck_integrations_provider",
        ),
        CheckConstraint(
            "auth_state IN ('ok', 'needs_reauth', 'disabled')", name="ck_integrations_auth_state"
        ),
        UniqueConstraint("household_id", "provider", name="uq_integrations_hh_provider"),
        UniqueConstraint("household_id", "id", name="uq_integrations_hh_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    secret_ref: Mapped[str] = mapped_column(Text, nullable=False)
    config_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    auth_state: Mapped[str] = mapped_column(Text, nullable=False, default="ok", server_default="ok")


class ExternalLink(Base):
    __tablename__ = "external_links"
    __table_args__ = (
        UniqueConstraint(
            "household_id", "provider", "remote_id", name="uq_ext_links_hh_provider_remote"
        ),
        UniqueConstraint(
            "household_id", "connection_id", "local_task_id", name="uq_ext_links_hh_conn_task"
        ),
        ForeignKeyConstraint(
            ["household_id", "connection_id"],
            ["integration_connections.household_id", "integration_connections.id"],
            ondelete="CASCADE",
            name="fk_ext_links_hh_conn",
        ),
        ForeignKeyConstraint(
            ["household_id", "local_task_id"],
            ["tasks.household_id", "tasks.id"],
            ondelete="CASCADE",
            name="fk_ext_links_hh_task",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    connection_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    local_task_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    remote_id: Mapped[str] = mapped_column(Text, nullable=False)
    last_hash: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    last_synced: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SyncOutbox(Base):
    __tablename__ = "sync_outbox"
    __table_args__ = (
        CheckConstraint("op IN ('upsert', 'complete', 'delete')", name="ck_sync_outbox_op"),
        ForeignKeyConstraint(
            ["household_id", "connection_id"],
            ["integration_connections.household_id", "integration_connections.id"],
            ondelete="CASCADE",
            name="fk_sync_outbox_hh_conn",
        ),
        Index(
            "idx_sync_outbox_pending",
            "next_attempt_at",
            postgresql_where=text("locked_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    connection_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    op: Mapped[str] = mapped_column(Text, nullable=False)
    payload_hash: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONVariant, nullable=False, default=dict)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    next_attempt_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )
    locked_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    endpoint: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    p256dh: Mapped[str] = mapped_column(Text, nullable=False)
    auth: Mapped[str] = mapped_column(Text, nullable=False)
    user_agent: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )


class TimeTracker(Base):
    __tablename__ = "time_trackers"
    __table_args__ = (
        CheckConstraint("visibility IN ('private', 'household')", name="ck_time_trackers_vis"),
        UniqueConstraint("household_id", "id", name="uq_time_trackers_hh_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    visibility: Mapped[str] = mapped_column(
        Text, nullable=False, default="private", server_default="private"
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    colour: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit: Mapped[str] = mapped_column(Text, nullable=False, default="h", server_default="h")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )


class TimeEntry(Base):
    __tablename__ = "time_entries"
    __table_args__ = (
        CheckConstraint("hours >= 0", name="ck_time_entries_hours_nonneg"),
        UniqueConstraint(
            "household_id", "tracker_id", "entry_date", name="uq_time_entries_hh_tracker_date"
        ),
        ForeignKeyConstraint(
            ["household_id", "tracker_id"],
            ["time_trackers.household_id", "time_trackers.id"],
            ondelete="CASCADE",
            name="fk_time_entries_hh_tracker",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    tracker_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    entry_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    hours: Mapped[decimal.Decimal] = mapped_column(Numeric, nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")


class UserAISettings(Base):
    __tablename__ = "user_ai_settings"
    __table_args__ = (
        CheckConstraint(
            "provider IN ('gemini', 'anthropic', 'openai')",
            name="ck_user_ai_settings_provider",
        ),
        UniqueConstraint(
            "household_id",
            "user_id",
            "provider",
            name="uq_user_ai_settings_hh_user_provider",
        ),
        Index("idx_user_ai_settings_hh_provider", "household_id", "provider"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=_new_uuid7)
    household_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("households.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    api_key_encrypted: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    api_key_hint: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    share_with_household: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: dt.datetime.now(dt.UTC),
        server_default=func.now(),
    )
