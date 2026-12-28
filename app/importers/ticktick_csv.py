import csv
import datetime as dt
import io
import re
import uuid
from dataclasses import dataclass
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deps import RequestContext
from app.models import Tag, Task, TaskList, TaskTag
from app.sync_outbox import compute_task_payload_hash

_STATUS_MAP: dict[str, str] = {
    "0": "open",
    "2": "done",
    "-1": "archived",
}

_PRIORITY_TO_MATRIX: dict[str, tuple[int, int]] = {
    "5": (1, 1),  # High -> Q1
    "3": (0, 1),  # Medium -> Q2
    "1": (1, 0),  # Low -> Q3
    "0": (0, 0),  # None -> Q4
}


@dataclass(frozen=True, slots=True)
class ParsedTickTickTask:
    list_name: str
    title: str
    notes: str
    status: str
    urgency: int
    importance: int
    due_date: dt.date | None
    tags: tuple[str, ...]
    external_task_id: str


@dataclass(frozen=True, slots=True)
class ImportSummary:
    dry_run: bool
    total_rows: int
    created_tasks: int
    skipped_tasks: int
    created_lists: int
    created_tags: int
    lists_preview: list[str]
    tags_preview: list[str]


def _parse_due_date(raw: str, *, timezone_name: str, is_all_day: bool) -> dt.date | None:
    value = raw.strip()
    if not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value)
    except ValueError:
        return None
    if is_all_day and parsed.tzinfo is not None:
        try:
            tz = ZoneInfo(timezone_name) if timezone_name else dt.UTC
        except ZoneInfoNotFoundError:
            tz = dt.UTC
        return parsed.astimezone(tz).date()
    return parsed.date()


def _normalize_notes(raw: str) -> str:
    return raw.replace("\r\n", "\n").replace("\r", "\n").strip()


def _parse_tags(raw: str) -> tuple[str, ...]:
    if not raw.strip():
        return ()
    parts = [p.strip() for p in re.split(r"[,;]", raw) if p.strip()]
    return tuple(dict.fromkeys(parts))


def parse_ticktick_csv(content: str) -> tuple[list[ParsedTickTickTask], int]:
    """Parse a TickTick v7.x CSV export.

    Returns ``(parsed_tasks, blank_title_skipped_count)``.
    Multi-line quoted metadata preamble rows are skipped until the header row
    containing ``Title`` and ``List Name`` is found.
    """
    reader = csv.reader(io.StringIO(content.lstrip("\ufeff")))
    header: list[str] | None = None
    parsed: list[ParsedTickTickTask] = []
    blank_titles = 0

    for row in reader:
        if header is None:
            if "Title" in row and "List Name" in row:
                header = row
            continue
        if not row or all(not cell.strip() for cell in row):
            continue

        record = {header[i]: row[i] if i < len(row) else "" for i in range(len(header))}
        title = record.get("Title", "").strip()
        if not title:
            blank_titles += 1
            continue

        list_name = record.get("List Name", "").strip() or "Inbox"
        status = _STATUS_MAP.get(record.get("Status", "0").strip(), "open")
        urgency, importance = _PRIORITY_TO_MATRIX.get(record.get("Priority", "0").strip(), (0, 0))
        is_all_day = record.get("Is All Day", "").strip().lower() == "true"
        due_date = _parse_due_date(
            record.get("Due Date", ""),
            timezone_name=record.get("Timezone", "").strip(),
            is_all_day=is_all_day,
        )
        notes = _normalize_notes(record.get("Content", ""))
        tags = _parse_tags(record.get("Tags", ""))

        parsed.append(
            ParsedTickTickTask(
                list_name=list_name,
                title=title,
                notes=notes,
                status=status,
                urgency=urgency,
                importance=importance,
                due_date=due_date,
                tags=tags,
                external_task_id=record.get("taskId", "").strip(),
            )
        )

    return parsed, blank_titles


def import_ticktick_csv(
    db: Session,
    ctx: RequestContext,
    content: str,
    *,
    dry_run: bool = False,
    visibility: str = "household",
) -> ImportSummary:
    """Idempotently import TickTick CSV tasks into a household."""
    parsed_tasks, blank_titles = parse_ticktick_csv(content)
    total_rows = len(parsed_tasks) + blank_titles

    existing_lists: dict[str, TaskList] = {
        lst.name: lst
        for lst in db.execute(select(TaskList).where(TaskList.household_id == ctx.household_id))
        .scalars()
        .all()
    }
    existing_tags: dict[str, Tag] = {
        tag.name: tag
        for tag in db.execute(select(Tag).where(Tag.household_id == ctx.household_id))
        .scalars()
        .all()
    }
    existing_keys: set[tuple[uuid.UUID | None, str, dt.date | None]] = {
        (t.list_id, t.title, t.due_date)
        for t in db.execute(
            select(Task.list_id, Task.title, Task.due_date).where(
                Task.household_id == ctx.household_id
            )
        ).all()
    }

    lists_to_create = sorted(
        {item.list_name for item in parsed_tasks if item.list_name not in existing_lists}
    )
    tags_to_create = sorted(
        {
            tag_name
            for item in parsed_tasks
            for tag_name in item.tags
            if tag_name not in existing_tags
        }
    )

    if dry_run:
        seen = set(existing_keys)
        would_create = 0
        skipped = blank_titles
        for item in parsed_tasks:
            existing_list = existing_lists.get(item.list_name)
            list_id = existing_list.id if existing_list is not None else None
            key = (list_id, item.title, item.due_date)
            if key in seen:
                skipped += 1
            else:
                seen.add(key)
                would_create += 1
        return ImportSummary(
            dry_run=True,
            total_rows=total_rows,
            created_tasks=would_create,
            skipped_tasks=skipped,
            created_lists=len(lists_to_create),
            created_tags=len(tags_to_create),
            lists_preview=lists_to_create,
            tags_preview=tags_to_create,
        )

    for name in lists_to_create:
        task_list = TaskList(
            household_id=ctx.household_id,
            owner_id=ctx.user_id,
            visibility=visibility,
            name=name,
        )
        db.add(task_list)
        existing_lists[name] = task_list

    for name in tags_to_create:
        tag = Tag(household_id=ctx.household_id, name=name)
        db.add(tag)
        existing_tags[name] = tag

    db.flush()

    created_tasks = 0
    skipped_tasks = blank_titles
    for item in parsed_tasks:
        list_id = existing_lists[item.list_name].id
        key = (list_id, item.title, item.due_date)
        if key in existing_keys:
            skipped_tasks += 1
            continue
        existing_keys.add(key)

        payload_hash = compute_task_payload_hash(
            title=item.title,
            notes=item.notes,
            status=item.status,
            due_date=item.due_date,
            list_id=list_id,
            assignee_id=None,
            visibility=visibility,
            urgency=item.urgency,
            importance=item.importance,
        )
        task = Task(
            household_id=ctx.household_id,
            owner_id=ctx.user_id,
            list_id=list_id,
            visibility=visibility,
            title=item.title,
            notes=item.notes,
            urgency=item.urgency,
            importance=item.importance,
            status=item.status,
            due_date=item.due_date,
            payload_hash=payload_hash,
        )
        db.add(task)
        db.flush()

        for tag_name in item.tags:
            db.add(
                TaskTag(
                    household_id=ctx.household_id,
                    task_id=task.id,
                    tag_id=existing_tags[tag_name].id,
                )
            )
        created_tasks += 1

    db.commit()
    return ImportSummary(
        dry_run=False,
        total_rows=total_rows,
        created_tasks=created_tasks,
        skipped_tasks=skipped_tasks,
        created_lists=len(lists_to_create),
        created_tags=len(tags_to_create),
        lists_preview=lists_to_create,
        tags_preview=tags_to_create,
    )
