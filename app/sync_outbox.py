import datetime as dt
import hashlib
import json
import uuid
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import IntegrationConnection, SyncOutbox, Task


def compute_task_payload_hash(
    *,
    title: str,
    notes: str,
    status: str,
    due_date: dt.date | None,
    list_id: uuid.UUID | None,
    assignee_id: uuid.UUID | None,
    visibility: str,
    urgency: int,
    importance: int,
    due_time: dt.time | None = None,
) -> str:
    canonical = {
        "title": title.strip(),
        "notes": notes,
        "status": status,
        "due_date": due_date.isoformat() if due_date is not None else None,
        "due_time": due_time.isoformat() if due_time is not None else None,
        "list_id": str(list_id) if list_id is not None else None,
        "assignee_id": str(assignee_id) if assignee_id is not None else None,
        "visibility": visibility,
        "urgency": urgency,
        "importance": importance,
    }
    blob = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def task_payload_json(task: Task) -> dict[str, Any]:
    return {
        "id": str(task.id),
        "owner_id": str(task.owner_id),
        "title": task.title,
        "notes": task.notes,
        "status": task.status,
        "due_date": task.due_date.isoformat() if task.due_date is not None else None,
        "due_time": task.due_time.isoformat() if task.due_time is not None else None,
        "list_id": str(task.list_id) if task.list_id is not None else None,
        "assignee_id": str(task.assignee_id) if task.assignee_id is not None else None,
        "visibility": task.visibility,
        "urgency": task.urgency,
        "importance": task.importance,
    }


def enqueue_outbox_for_connections(
    db: Session,
    *,
    household_id: uuid.UUID,
    entity_id: uuid.UUID,
    op: str,
    payload_hash: str,
    payload_json: dict[str, Any],
) -> int:
    """Enqueue sync_outbox entries for all enabled household integration connections."""
    connections = (
        db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.household_id == household_id,
                IntegrationConnection.enabled.is_(True),
            )
        )
        .scalars()
        .all()
    )
    count = 0
    for conn in connections:
        if conn.provider == "google_calendar" and not bool(
            (conn.config_json or {}).get("push_tasks", False)
        ):
            continue
        db.add(
            SyncOutbox(
                household_id=household_id,
                connection_id=conn.id,
                entity_id=entity_id,
                op=op,
                payload_hash=payload_hash,
                payload_json=payload_json,
            )
        )
        count += 1
    return count


def build_pg_task_update_returning_sql(columns: list[str]) -> str:
    """Build PG 18 UPDATE ... RETURNING WITH (OLD AS before, NEW AS after) CTE SQL."""
    assignments = ", ".join(f"{col} = :{col}" for col in columns)
    return (
        "WITH changed AS ("
        f"  UPDATE tasks SET {assignments} "
        "  WHERE id = :task_id AND household_id = :household_id "
        "  RETURNING WITH (OLD AS before, NEW AS after) "
        "    before.status AS old_status, "
        "    before.payload_hash AS old_hash, "
        "    after.id AS id, "
        "    after.owner_id AS owner_id, "
        "    after.household_id AS household_id, "
        "    after.title AS title, "
        "    after.notes AS notes, "
        "    after.status AS status, "
        "    after.due_date AS due_date, "
        "    after.due_time AS due_time, "
        "    after.list_id AS list_id, "
        "    after.assignee_id AS assignee_id, "
        "    after.visibility AS visibility, "
        "    after.urgency AS urgency, "
        "    after.importance AS importance, "
        "    after.payload_hash AS new_hash"
        "), enqueued AS ("
        "  INSERT INTO sync_outbox ("
        "    household_id, connection_id, entity_id, op, payload_hash, payload_json"
        "  ) "
        "  SELECT "
        "    c.household_id, ic.id, c.id, "
        "    CASE WHEN c.old_status <> 'done' AND c.status = 'done' "
        "         THEN 'complete' ELSE 'upsert' END, "
        "    c.new_hash, "
        "    jsonb_build_object("
        "      'id', c.id, 'owner_id', c.owner_id, 'title', c.title, 'notes', c.notes, "
        "      'status', c.status, "
        "      'due_date', c.due_date, 'due_time', c.due_time, "
        "      'list_id', c.list_id, 'assignee_id', c.assignee_id, "
        "      'visibility', c.visibility, 'urgency', c.urgency, 'importance', c.importance"
        "    ) "
        "  FROM changed c "
        "  JOIN integration_connections ic "
        "    ON ic.household_id = c.household_id AND ic.enabled = true "
        "   AND (ic.provider <> 'google_calendar' "
        "        OR COALESCE((ic.config_json->>'push_tasks')::boolean, false) = true) "
        "  WHERE c.old_hash IS DISTINCT FROM c.new_hash "
        "    AND c.visibility = 'household'"
        ") "
        "SELECT id, old_status, old_hash, new_hash FROM changed"
    )


def apply_task_update_with_outbox(
    db: Session,
    *,
    task: Task,
    updates: dict[str, Any],
) -> None:
    """Update a task and enqueue outbox ops on payload_hash diff.

    On PostgreSQL 18 this executes a single round-trip using
    ``RETURNING WITH (OLD AS before, NEW AS after)``.
    On other dialects (e.g. SQLite in offline tests) it applies the update and
    enqueues using the same hash-diff semantics.
    """
    old_status = task.status
    old_hash = task.payload_hash

    new_values = {
        "title": updates.get("title", task.title),
        "notes": updates.get("notes", task.notes),
        "status": updates.get("status", task.status),
        "due_date": updates.get("due_date", task.due_date),
        "due_time": updates.get("due_time", task.due_time),
        "list_id": updates.get("list_id", task.list_id),
        "assignee_id": updates.get("assignee_id", task.assignee_id),
        "visibility": updates.get("visibility", task.visibility),
        "urgency": updates.get("urgency", task.urgency),
        "importance": updates.get("importance", task.importance),
    }
    new_hash = compute_task_payload_hash(**new_values)
    now = dt.datetime.now(dt.UTC)

    # Reset notified_at if schedule changed or task was reopened.
    should_reset_notify = (
        ("due_date" in updates and updates["due_date"] != task.due_date)
        or ("due_time" in updates and updates["due_time"] != task.due_time)
        or (old_status == "done" and new_values["status"] == "open")
    )
    if should_reset_notify and "notified_at" not in updates:
        updates = {**updates, "notified_at": None}

    dialect_name = db.get_bind().dialect.name
    if dialect_name == "postgresql":
        cols = [*updates.keys(), "payload_hash", "updated_at"]
        params: dict[str, Any] = {
            **updates,
            "payload_hash": new_hash,
            "updated_at": now,
            "task_id": task.id,
            "household_id": task.household_id,
        }
        sql = build_pg_task_update_returning_sql(cols)
        db.execute(text(sql), params)
        db.expire(task)
        return

    for key, value in updates.items():
        setattr(task, key, value)
    task.payload_hash = new_hash
    task.updated_at = now
    db.flush()

    if old_hash != new_hash and task.visibility == "household":
        op = "complete" if old_status != "done" and task.status == "done" else "upsert"
        enqueue_outbox_for_connections(
            db,
            household_id=task.household_id,
            entity_id=task.id,
            op=op,
            payload_hash=new_hash,
            payload_json=task_payload_json(task),
        )
