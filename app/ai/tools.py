import datetime as dt
import decimal
import re
import uuid
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.providers import ToolDefinition
from app.deps import RequestContext
from app.habits_stats import compute_habit_stats
from app.models import (
    Habit,
    HabitLog,
    Household,
    HouseholdMember,
    Tag,
    Task,
    TaskList,
    TaskTag,
    TimeEntry,
)
from app.models import TimeTracker as TimeTrackerModel
from app.models import User as UserModel
from app.schemas import AIActionReceipt
from app.sync_outbox import (
    compute_task_payload_hash,
    enqueue_outbox_for_connections,
    task_payload_json,
)

_TIME_RE = re.compile(r"^\d{2}:\d{2}$")

TOOL_DEFINITIONS: list[ToolDefinition] = [
    ToolDefinition(
        name="create_task",
        description=(
            "Create a new task or reminder in OpenTick (use for requests like 'remind me to...', "
            "'remember to...', 'add a task', 'add a to-do', or adding items to a list). "
            "Defaults to the Inbox list (if present) and household visibility unless the user "
            "specifies otherwise."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Concise task title.",
                },
                "notes": {
                    "type": "string",
                    "description": "Optional extra details or notes.",
                },
                "list_name": {
                    "type": "string",
                    "description": "Name of an existing list to add the task to.",
                },
                "assignee_name": {
                    "type": "string",
                    "description": "Display name of a household member to assign the task to.",
                },
                "visibility": {
                    "type": "string",
                    "enum": ["household", "private"],
                    "description": "Use 'private' only for a personal/private task.",
                },
                "urgency": {
                    "type": "boolean",
                    "description": "True if urgent / time-sensitive, else false.",
                },
                "importance": {
                    "type": "boolean",
                    "description": "True if important / high impact, else false.",
                },
                "due_date": {
                    "type": "string",
                    "description": "Due date in YYYY-MM-DD format.",
                },
                "due_time": {
                    "type": "string",
                    "description": "Optional due time in 24-hour HH:MM format.",
                },
                "repeat_freq": {
                    "type": "string",
                    "enum": ["daily", "weekly", "weekdays"],
                    "description": "Optional recurrence frequency.",
                },
                "repeat_days": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "Weekday indices (0=Mon..6=Sun) when repeat_freq is 'weekly'.",
                },
                "tag_names": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional tag names to attach (existing tags matched by name).",
                },
            },
            "required": ["title"],
        },
    ),
    ToolDefinition(
        name="create_habit",
        description=(
            "Create or track a new habit or daily routine in OpenTick (use for 'track this as a "
            "habit', 'new habit', 'build/break a habit'). Supports optional reminder_times in "
            "24-hour HH:MM format (e.g., morning -> '09:00', afternoon -> '14:00', "
            "evening -> '20:00')."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Habit name.",
                },
                "visibility": {
                    "type": "string",
                    "enum": ["private", "household"],
                    "description": "Defaults to 'private'.",
                },
                "kind": {
                    "type": "string",
                    "enum": ["positive", "avoid"],
                    "description": "'positive' to build a habit, 'avoid' to break one.",
                },
                "target_type": {
                    "type": "string",
                    "enum": ["boolean", "numeric"],
                    "description": "Use 'numeric' when a quantitative target is mentioned.",
                },
                "target_value": {
                    "type": "number",
                    "description": "Numeric target value (only when target_type is 'numeric').",
                },
                "frequency_type": {
                    "type": "string",
                    "enum": ["daily", "weekly", "weekdays"],
                    "description": "Defaults to 'daily'.",
                },
                "reminder_times": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Zero or more reminder times in 24-hour HH:MM format.",
                },
            },
            "required": ["name"],
        },
    ),
    ToolDefinition(
        name="log_time",
        description=(
            "Log hours or overtime to an existing OpenTick time tracker (use for 'log an hour "
            "of...', 'log time', 'record overtime'). Use mode='add' (default) to add hours to "
            "what is already logged on that date, or mode='set' to replace the day's total."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "tracker_name": {
                    "type": "string",
                    "description": "Name of an existing time tracker.",
                },
                "hours": {
                    "type": "number",
                    "description": "Number of hours (non-negative).",
                },
                "entry_date": {
                    "type": "string",
                    "description": "Date in YYYY-MM-DD format. Defaults to today.",
                },
                "mode": {
                    "type": "string",
                    "enum": ["add", "set"],
                    "description": "'add' to increment existing hours, 'set' to overwrite.",
                },
                "note": {
                    "type": "string",
                    "description": "Optional note describing the work.",
                },
            },
            "required": ["tracker_name", "hours"],
        },
    ),
    ToolDefinition(
        name="list_today_tasks",
        description=(
            "Read-only: list the user's visible open tasks and reminders due today or overdue "
            "in OpenTick (optionally including upcoming tasks due in the next 7 days). "
            "Use for 'what tasks do I have today', 'what's due', 'my reminders'."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "include_upcoming": {
                    "type": "boolean",
                    "description": "Include tasks due in the next 7 days.",
                },
            },
        },
    ),
    ToolDefinition(
        name="get_habit_streaks",
        description=(
            "Read-only: return current streak, longest streak, and whether each visible habit "
            "is done today in OpenTick (use for 'habit streaks', 'how are my habits doing')."
        ),
        parameters_schema={
            "type": "object",
            "properties": {},
        },
    ),
    ToolDefinition(
        name="get_time_summary",
        description=(
            "Read-only: return total hours and overtime logged per visible time tracker in "
            "OpenTick for a given month (defaults to the current month)."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "month": {
                    "type": "string",
                    "description": "Optional month in YYYY-MM format. Defaults to current month.",
                },
            },
        },
    ),
]


def _household_timezone(db: Session, household_id: uuid.UUID) -> dt.tzinfo:
    hh = db.get(Household, household_id)
    tz_name = hh.timezone if hh is not None else "Europe/London"
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return dt.UTC


def _today_in_household(db: Session, household_id: uuid.UUID) -> dt.date:
    return dt.datetime.now(_household_timezone(db, household_id)).date()


def _parse_iso_date(raw: Any) -> dt.date | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    return dt.date.fromisoformat(raw.strip())


def _parse_hhmm(raw: Any) -> dt.time | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    value = raw.strip()
    if not _TIME_RE.match(value):
        raise ValueError(f"Invalid time format '{value}'; expected HH:MM.")
    return dt.time.fromisoformat(f"{value}:00")


def _visible_lists(db: Session, ctx: RequestContext) -> list[TaskList]:
    return list(
        db.execute(
            select(TaskList)
            .where(
                TaskList.household_id == ctx.household_id,
                or_(TaskList.visibility == "household", TaskList.owner_id == ctx.user_id),
            )
            .order_by(TaskList.name.asc())
        )
        .scalars()
        .all()
    )


def _visible_trackers(db: Session, ctx: RequestContext) -> list[TimeTrackerModel]:
    return list(
        db.execute(
            select(TimeTrackerModel)
            .where(
                TimeTrackerModel.household_id == ctx.household_id,
                or_(
                    TimeTrackerModel.visibility == "household",
                    TimeTrackerModel.owner_id == ctx.user_id,
                ),
            )
            .order_by(TimeTrackerModel.name.asc())
        )
        .scalars()
        .all()
    )


def _household_members(db: Session, ctx: RequestContext) -> list[tuple[uuid.UUID, str]]:
    rows = db.execute(
        select(UserModel.id, UserModel.display_name)
        .join(HouseholdMember, HouseholdMember.user_id == UserModel.id)
        .where(HouseholdMember.household_id == ctx.household_id)
        .order_by(UserModel.display_name.asc())
    ).all()
    return [(r[0], r[1]) for r in rows]


def _resolve_list(lists: list[TaskList], list_name: str | None) -> TaskList | None:
    if list_name:
        needle = list_name.strip().lower()
        for item in lists:
            if item.name.lower() == needle:
                return item
        for item in lists:
            if needle in item.name.lower():
                return item
        return None
    for item in lists:
        if item.name.lower() == "inbox":
            return item
    return None


def _resolve_tracker(
    trackers: list[TimeTrackerModel], tracker_name: str
) -> tuple[TimeTrackerModel | None, str | None]:
    needle = tracker_name.strip().lower()
    exact = [t for t in trackers if t.name.lower() == needle]
    if len(exact) == 1:
        return exact[0], None
    partial = [t for t in trackers if needle in t.name.lower() or t.name.lower() in needle]
    if len(partial) == 1:
        return partial[0], None
    if len(partial) > 1:
        names = ", ".join(t.name for t in partial)
        return None, f"Multiple trackers match '{tracker_name}': {names}. Please clarify which one."
    available = ", ".join(t.name for t in trackers) or "none"
    return (
        None,
        f"No time tracker named '{tracker_name}' found. Available trackers: {available}.",
    )


def execute_tool(
    db: Session,
    ctx: RequestContext,
    tool_name: str,
    arguments: dict[str, Any],
) -> tuple[dict[str, Any], AIActionReceipt | None]:
    try:
        if tool_name == "create_task":
            return _exec_create_task(db, ctx, arguments)
        if tool_name == "create_habit":
            return _exec_create_habit(db, ctx, arguments)
        if tool_name == "log_time":
            return _exec_log_time(db, ctx, arguments)
        if tool_name == "list_today_tasks":
            return _exec_list_today_tasks(db, ctx, arguments)
        if tool_name == "get_habit_streaks":
            return _exec_get_habit_streaks(db, ctx)
        if tool_name == "get_time_summary":
            return _exec_get_time_summary(db, ctx, arguments)
        return {"ok": False, "error": f"Unknown tool: {tool_name}"}, None
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}, None


def _exec_create_task(
    db: Session, ctx: RequestContext, args: dict[str, Any]
) -> tuple[dict[str, Any], AIActionReceipt | None]:
    raw_title = args.get("title")
    if not isinstance(raw_title, str) or not raw_title.strip():
        return {"ok": False, "error": "Task title is required."}, None
    title = raw_title.strip()[:500]
    notes = str(args.get("notes") or "")

    visibility = args.get("visibility", "household")
    if visibility not in ("household", "private"):
        visibility = "household"

    urgency = 1 if bool(args.get("urgency")) else 0
    importance = 1 if bool(args.get("importance")) else 0
    due_date = _parse_iso_date(args.get("due_date"))
    due_time = _parse_hhmm(args.get("due_time"))

    lists = _visible_lists(db, ctx)
    list_name_arg = args.get("list_name")
    target_list = _resolve_list(lists, list_name_arg if isinstance(list_name_arg, str) else None)
    if isinstance(list_name_arg, str) and list_name_arg.strip() and target_list is None:
        available = ", ".join(item.name for item in lists) or "Inbox"
        return {
            "ok": False,
            "error": f"List '{list_name_arg}' not found. Available lists: {available}.",
        }, None

    assignee_id: uuid.UUID | None = ctx.user_id
    assignee_name_arg = args.get("assignee_name")
    if isinstance(assignee_name_arg, str) and assignee_name_arg.strip():
        needle = assignee_name_arg.strip().lower()
        members = _household_members(db, ctx)
        matched = next((m[0] for m in members if needle in m[1].lower()), None)
        if matched is None:
            names = ", ".join(m[1] for m in members)
            return {
                "ok": False,
                "error": f"Member '{assignee_name_arg}' not found. Household members: {names}.",
            }, None
        assignee_id = matched

    repeat_rule: dict[str, Any] | None = None
    repeat_freq = args.get("repeat_freq")
    if repeat_freq in ("daily", "weekly", "weekdays"):
        raw_days = args.get("repeat_days")
        days = (
            [int(d) for d in raw_days if isinstance(d, int) and 0 <= d <= 6]
            if isinstance(raw_days, list)
            else []
        )
        repeat_rule = {"freq": repeat_freq, "days": days}

    payload_hash = compute_task_payload_hash(
        title=title,
        notes=notes,
        status="open",
        due_date=due_date,
        due_time=due_time,
        list_id=target_list.id if target_list else None,
        assignee_id=assignee_id,
        visibility=visibility,
        urgency=urgency,
        importance=importance,
    )

    task = Task(
        household_id=ctx.household_id,
        owner_id=ctx.user_id,
        assignee_id=assignee_id,
        list_id=target_list.id if target_list else None,
        visibility=visibility,
        title=title,
        notes=notes,
        urgency=urgency,
        importance=importance,
        status="open",
        due_date=due_date,
        due_time=due_time,
        repeat_rule=repeat_rule,
        payload_hash=payload_hash,
    )
    db.add(task)
    db.flush()

    raw_tags = args.get("tag_names")
    if isinstance(raw_tags, list) and raw_tags:
        lower_names = {str(t).strip().lower() for t in raw_tags if str(t).strip()}
        if lower_names:
            existing_tags = (
                db.execute(select(Tag).where(Tag.household_id == ctx.household_id)).scalars().all()
            )
            for tag in existing_tags:
                if tag.name.lower() in lower_names:
                    db.add(TaskTag(household_id=ctx.household_id, task_id=task.id, tag_id=tag.id))

    if task.visibility == "household":
        enqueue_outbox_for_connections(
            db,
            household_id=ctx.household_id,
            entity_id=task.id,
            op="upsert",
            payload_hash=payload_hash,
            payload_json=task_payload_json(task),
        )

    db.commit()
    db.refresh(task)

    bits = [f'"{task.title}"']
    if target_list:
        bits.append(target_list.name)
    if due_date:
        when = due_date.isoformat()
        if due_time:
            when = f"{when} {due_time.strftime('%H:%M')}"
        bits.append(when)
    summary = " · ".join(bits)

    return (
        {
            "ok": True,
            "task_id": str(task.id),
            "title": task.title,
            "list_name": target_list.name if target_list else None,
            "due_date": due_date.isoformat() if due_date else None,
            "due_time": due_time.strftime("%H:%M") if due_time else None,
            "eisenhower_quadrant": task.eisenhower_quadrant,
        },
        AIActionReceipt(
            action="create_task",
            summary=summary,
            entity_id=task.id,
            created_new=True,
        ),
    )


def _exec_create_habit(
    db: Session, ctx: RequestContext, args: dict[str, Any]
) -> tuple[dict[str, Any], AIActionReceipt | None]:
    raw_name = args.get("name")
    if not isinstance(raw_name, str) or not raw_name.strip():
        return {"ok": False, "error": "Habit name is required."}, None
    name = raw_name.strip()[:200]

    visibility = args.get("visibility", "private")
    if visibility not in ("private", "household"):
        visibility = "private"

    kind = args.get("kind", "positive")
    if kind not in ("positive", "avoid"):
        kind = "positive"

    target_type = args.get("target_type", "boolean")
    if target_type not in ("boolean", "numeric"):
        target_type = "boolean"

    target_value: decimal.Decimal | None = None
    if target_type == "numeric" and args.get("target_value") is not None:
        target_value = decimal.Decimal(str(args["target_value"]))

    freq_type = args.get("frequency_type", "daily")
    if freq_type not in ("daily", "weekly", "weekdays"):
        freq_type = "daily"

    raw_reminders = args.get("reminder_times")
    reminder_times: list[str] = []
    if isinstance(raw_reminders, list):
        valid = [
            item.strip()
            for item in raw_reminders
            if isinstance(item, str) and _TIME_RE.match(item.strip())
        ]
        reminder_times = sorted(set(valid))

    frequency_config: dict[str, Any] = {"type": freq_type}
    if reminder_times:
        frequency_config["reminder_times"] = reminder_times

    habit = Habit(
        household_id=ctx.household_id,
        owner_id=ctx.user_id,
        visibility=visibility,
        name=name,
        kind=kind,
        target_type=target_type,
        target_value=target_value,
        frequency_config=frequency_config,
    )
    db.add(habit)
    db.commit()
    db.refresh(habit)

    bits = [f'"{habit.name}"', freq_type]
    if reminder_times:
        bits.append(", ".join(reminder_times))
    summary = " · ".join(bits)

    return (
        {
            "ok": True,
            "habit_id": str(habit.id),
            "name": habit.name,
            "frequency_type": freq_type,
            "reminder_times": reminder_times,
        },
        AIActionReceipt(
            action="create_habit",
            summary=summary,
            entity_id=habit.id,
            created_new=True,
        ),
    )


def _exec_log_time(
    db: Session, ctx: RequestContext, args: dict[str, Any]
) -> tuple[dict[str, Any], AIActionReceipt | None]:
    raw_tracker = args.get("tracker_name")
    if not isinstance(raw_tracker, str) or not raw_tracker.strip():
        return {"ok": False, "error": "tracker_name is required."}, None

    raw_hours = args.get("hours")
    if raw_hours is None:
        return {"ok": False, "error": "hours is required."}, None
    hours = float(raw_hours)
    if hours < 0:
        return {"ok": False, "error": "hours must be non-negative."}, None

    trackers = _visible_trackers(db, ctx)
    tracker, error = _resolve_tracker(trackers, raw_tracker)
    if error is not None or tracker is None:
        return {"ok": False, "error": error or "Tracker not found."}, None

    entry_date = _parse_iso_date(args.get("entry_date")) or _today_in_household(
        db, ctx.household_id
    )
    mode = args.get("mode", "add")
    if mode not in ("add", "set"):
        mode = "add"
    note_arg = str(args.get("note") or "").strip()

    existing = db.execute(
        select(TimeEntry).where(
            TimeEntry.household_id == ctx.household_id,
            TimeEntry.tracker_id == tracker.id,
            TimeEntry.entry_date == entry_date,
        )
    ).scalar_one_or_none()

    if existing is None:
        new_hours = decimal.Decimal(str(round(hours, 4)))
        entry = TimeEntry(
            household_id=ctx.household_id,
            tracker_id=tracker.id,
            entry_date=entry_date,
            hours=new_hours,
            note=note_arg,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        previous_hours: float | None = None
        previous_note: str | None = None
        created_new = True
        total_hours = float(entry.hours)
        entry_id = entry.id
    else:
        previous_hours = float(existing.hours)
        previous_note = existing.note
        created_new = False
        updated_hours = previous_hours + hours if mode == "add" else hours
        existing.hours = decimal.Decimal(str(round(updated_hours, 4)))
        if note_arg:
            existing.note = (
                f"{existing.note}; {note_arg}" if (mode == "add" and existing.note) else note_arg
            )
        db.commit()
        db.refresh(existing)
        total_hours = float(existing.hours)
        entry_id = existing.id

    summary = f"{hours:g}{tracker.unit} on {tracker.name} · {entry_date.isoformat()}"
    if not created_new and mode == "add":
        summary = f"{summary} (total {total_hours:g}{tracker.unit})"

    return (
        {
            "ok": True,
            "entry_id": str(entry_id),
            "tracker_name": tracker.name,
            "entry_date": entry_date.isoformat(),
            "logged_hours": hours,
            "total_hours": total_hours,
        },
        AIActionReceipt(
            action="log_time",
            summary=summary,
            entity_id=entry_id,
            tracker_id=tracker.id,
            entry_date=entry_date,
            previous_hours=previous_hours,
            previous_note=previous_note,
            created_new=created_new,
        ),
    )


def _exec_list_today_tasks(
    db: Session, ctx: RequestContext, args: dict[str, Any]
) -> tuple[dict[str, Any], AIActionReceipt | None]:
    today = _today_in_household(db, ctx.household_id)
    include_upcoming = bool(args.get("include_upcoming"))
    cutoff = today + dt.timedelta(days=7) if include_upcoming else today

    rows = (
        db.execute(
            select(Task)
            .where(
                Task.household_id == ctx.household_id,
                or_(Task.visibility == "household", Task.owner_id == ctx.user_id),
                Task.status == "open",
                Task.due_date.is_not(None),
                Task.due_date <= cutoff,
            )
            .order_by(Task.due_date.asc(), Task.due_time.asc().nulls_last())
            .limit(30)
        )
        .scalars()
        .all()
    )
    items = [
        {
            "title": t.title,
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "due_time": t.due_time.strftime("%H:%M") if t.due_time else None,
            "quadrant": t.eisenhower_quadrant,
            "overdue": bool(t.due_date and t.due_date < today),
        }
        for t in rows
    ]
    return {"ok": True, "today": today.isoformat(), "count": len(items), "tasks": items}, None


def _exec_get_habit_streaks(
    db: Session, ctx: RequestContext
) -> tuple[dict[str, Any], AIActionReceipt | None]:
    today = _today_in_household(db, ctx.household_id)
    habits = (
        db.execute(
            select(Habit)
            .where(
                Habit.household_id == ctx.household_id,
                or_(Habit.visibility == "household", Habit.owner_id == ctx.user_id),
            )
            .order_by(Habit.name.asc())
        )
        .scalars()
        .all()
    )
    results: list[dict[str, Any]] = []
    for habit in habits:
        logs = list(
            db.execute(
                select(HabitLog).where(
                    HabitLog.household_id == ctx.household_id,
                    HabitLog.habit_id == habit.id,
                )
            )
            .scalars()
            .all()
        )
        stats = compute_habit_stats(logs, as_of=today)
        done_today = any(log.log_date == today and log.status == "done" for log in logs)
        results.append(
            {
                "name": habit.name,
                "current_streak": stats.current_streak,
                "longest_streak": stats.longest_streak,
                "done_today": done_today,
            }
        )
    return {"ok": True, "today": today.isoformat(), "habits": results}, None


def _exec_get_time_summary(
    db: Session, ctx: RequestContext, args: dict[str, Any]
) -> tuple[dict[str, Any], AIActionReceipt | None]:
    today = _today_in_household(db, ctx.household_id)
    raw_month = args.get("month")
    if isinstance(raw_month, str) and len(raw_month.strip()) == 7:
        try:
            year_str, month_str = raw_month.strip().split("-")
            year, month = int(year_str), int(month_str)
            start = dt.date(year, month, 1)
        except ValueError:
            return {"ok": False, "error": "Invalid month format; expected YYYY-MM."}, None
    else:
        start = dt.date(today.year, today.month, 1)

    end = (
        dt.date(start.year + 1, 1, 1)
        if start.month == 12
        else dt.date(start.year, start.month + 1, 1)
    )
    trackers = _visible_trackers(db, ctx)
    summary: list[dict[str, Any]] = []
    for tracker in trackers:
        entries = (
            db.execute(
                select(TimeEntry).where(
                    TimeEntry.household_id == ctx.household_id,
                    TimeEntry.tracker_id == tracker.id,
                    TimeEntry.entry_date >= start,
                    TimeEntry.entry_date < end,
                )
            )
            .scalars()
            .all()
        )
        total = round(sum(float(e.hours) for e in entries), 2)
        summary.append(
            {
                "tracker": tracker.name,
                "unit": tracker.unit,
                "month_total": total,
                "entries_count": len(entries),
            }
        )
    return {
        "ok": True,
        "month": start.strftime("%Y-%m"),
        "trackers": summary,
    }, None
