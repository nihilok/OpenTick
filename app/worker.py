import datetime as dt
import logging
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.base import BoardAdapter, BoardAuthError
from app.adapters.skylight import resolve_adapter
from app.config import get_settings
from app.db import get_session_factory
from app.models import ExternalLink, IntegrationConnection, SyncOutbox, Task
from app.push import dispatch_due_notifications
from app.sync_outbox import compute_task_payload_hash

logger = logging.getLogger("opentick.worker")

AdapterResolver = Callable[[IntegrationConnection], BoardAdapter]


@dataclass(frozen=True, slots=True)
class WorkerBatchResult:
    claimed: int
    succeeded: int
    skipped: int
    auth_tripped: int
    retried: int


def _default_resolver(conn: IntegrationConnection) -> BoardAdapter:
    settings = get_settings()
    return resolve_adapter(
        conn.provider,
        secret_ref=conn.secret_ref,
        config_json=conn.config_json,
        skylight_enabled=settings.skylight_enabled,
    )


def build_claim_query(now: dt.datetime, *, limit: int = 25) -> object:
    return (
        select(SyncOutbox)
        .where(
            SyncOutbox.locked_at.is_(None),
            SyncOutbox.next_attempt_at <= now,
        )
        .order_by(SyncOutbox.next_attempt_at.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
    )


def claim_outbox_batch(
    db: Session,
    *,
    limit: int = 25,
    now: dt.datetime | None = None,
) -> list[SyncOutbox]:
    """Claim pending outbox rows using ``FOR UPDATE SKIP LOCKED`` on PostgreSQL."""
    current = now if now is not None else dt.datetime.now(dt.UTC)
    stmt = (
        select(SyncOutbox)
        .where(
            SyncOutbox.locked_at.is_(None),
            SyncOutbox.next_attempt_at <= current,
        )
        .order_by(SyncOutbox.next_attempt_at.asc())
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    rows = list(db.execute(stmt).scalars().all())
    for row in rows:
        row.locked_at = current
    db.flush()
    return rows


def process_outbox_batch(
    db: Session,
    *,
    adapter_resolver: AdapterResolver | None = None,
    limit: int = 25,
    now: dt.datetime | None = None,
) -> WorkerBatchResult:
    """Process one batch of pending sync_outbox rows with auth circuit breaking."""
    current = now if now is not None else dt.datetime.now(dt.UTC)
    resolver = adapter_resolver if adapter_resolver is not None else _default_resolver

    rows = claim_outbox_batch(db, limit=limit, now=current)
    succeeded = 0
    skipped = 0
    auth_tripped = 0
    retried = 0

    for item in rows:
        conn = db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.household_id == item.household_id,
                IntegrationConnection.id == item.connection_id,
            )
        ).scalar_one_or_none()

        if conn is None or not conn.enabled or conn.auth_state != "ok":
            # Avoid retry storms when disabled or waiting for re-auth.
            item.locked_at = None
            skipped += 1
            continue

        if conn.provider == "google_calendar" and not bool(
            (conn.config_json or {}).get("push_tasks", False)
        ):
            # Outbound GCal task pushes are opt-in (config_json.push_tasks = true).
            db.delete(item)
            skipped += 1
            continue

        existing_link = db.execute(
            select(ExternalLink).where(
                ExternalLink.household_id == item.household_id,
                ExternalLink.connection_id == conn.id,
                ExternalLink.local_task_id == item.entity_id,
            )
        ).scalar_one_or_none()

        try:
            adapter = resolver(conn)
            if item.op in ("upsert", "complete"):
                task_exists = (
                    db.execute(
                        select(Task.id).where(
                            Task.household_id == item.household_id,
                            Task.id == item.entity_id,
                        )
                    ).scalar_one_or_none()
                    is not None
                )
                if not task_exists:
                    # Task was deleted locally before this outbox item was processed.
                    # Drop it instead of pushing a ghost copy to the remote board.
                    db.delete(item)
                    skipped += 1
                    continue

            if item.op == "upsert":
                remote_id = adapter.upsert(
                    item.payload_json,
                    remote_id=existing_link.remote_id if existing_link is not None else None,
                )
                with db.begin_nested():
                    if existing_link is not None:
                        existing_link.remote_id = remote_id
                        existing_link.last_hash = item.payload_hash
                        existing_link.last_synced = current
                    else:
                        db.add(
                            ExternalLink(
                                household_id=item.household_id,
                                connection_id=conn.id,
                                provider=conn.provider,
                                local_task_id=item.entity_id,
                                remote_id=remote_id,
                                last_hash=item.payload_hash,
                                last_synced=current,
                            )
                        )
                        db.flush()
            elif item.op == "complete":
                if existing_link is not None:
                    adapter.complete(existing_link.remote_id)
                    existing_link.last_hash = item.payload_hash
                    existing_link.last_synced = current
            elif item.op == "delete":
                raw_remote_id = (item.payload_json or {}).get("remote_id")
                remote_id_to_delete = (
                    existing_link.remote_id
                    if existing_link is not None
                    else (str(raw_remote_id).strip() if raw_remote_id else None)
                )
                if remote_id_to_delete is not None:
                    adapter.delete(remote_id_to_delete)
                if existing_link is not None:
                    db.delete(existing_link)

            db.delete(item)
            succeeded += 1
        except BoardAuthError as exc:
            logger.warning(
                "Auth circuit breaker tripped for connection %s (%s): %s",
                conn.id,
                conn.provider,
                exc,
            )
            conn.auth_state = "needs_reauth"
            item.locked_at = None
            auth_tripped += 1
        except Exception as exc:
            logger.warning("Transient sync error for outbox %s: %s", item.id, exc)
            item.attempts += 1
            backoff_seconds = min(3600, 30 * (2**item.attempts))
            item.next_attempt_at = current + dt.timedelta(seconds=backoff_seconds)
            item.locked_at = None
            retried += 1

    db.commit()
    return WorkerBatchResult(
        claimed=len(rows),
        succeeded=succeeded,
        skipped=skipped,
        auth_tripped=auth_tripped,
        retried=retried,
    )


def _parse_iso_date(raw: Any) -> dt.date | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        return dt.date.fromisoformat(raw[:10])
    except ValueError:
        return None


def _parse_iso_time(raw: Any) -> dt.time | None:
    if not raw or not isinstance(raw, str):
        return None
    val = raw.strip()
    for candidate in (val, val[:5]):
        try:
            return dt.time.fromisoformat(candidate)
        except ValueError:
            continue
    return None


def _build_category_user_map(config_json: dict[str, Any] | None) -> dict[str, uuid.UUID]:
    raw_map = (config_json or {}).get("user_category_map") or {}
    if not isinstance(raw_map, dict):
        return {}
    inverted: dict[str, uuid.UUID] = {}
    for user_id_str, cat_id in raw_map.items():
        if cat_id is None:
            continue
        try:
            inverted[str(cat_id)] = uuid.UUID(str(user_id_str))
        except ValueError:
            continue
    return inverted


def pull_inbound_completions(
    db: Session,
    *,
    adapter_resolver: AdapterResolver | None = None,
    now: dt.datetime | None = None,
    window_days: int = 7,
) -> int:
    """Pull remote completions and new open chores for mapped profiles without echo loops."""
    current = now if now is not None else dt.datetime.now(dt.UTC)
    resolver = adapter_resolver if adapter_resolver is not None else _default_resolver
    after = current.date().isoformat()
    before = (current.date() + dt.timedelta(days=window_days)).isoformat()
    status_after = (current.date() - dt.timedelta(days=window_days)).isoformat()

    connections = list(
        db.execute(
            select(IntegrationConnection).where(
                IntegrationConnection.enabled.is_(True),
                IntegrationConnection.auth_state == "ok",
                IntegrationConnection.provider == "skylight",
            )
        )
        .scalars()
        .all()
    )
    updated_count = 0
    for conn in connections:
        links = list(
            db.execute(
                select(ExternalLink).where(
                    ExternalLink.household_id == conn.household_id,
                    ExternalLink.connection_id == conn.id,
                )
            )
            .scalars()
            .all()
        )
        linked_remote_ids = {link.remote_id for link in links}
        # Skip remote_ids that already have a pending delete in sync_outbox so we
        # never re-import a task while its remote deletion is still in flight.
        pending_delete_payloads = (
            db.execute(
                select(SyncOutbox.payload_json).where(
                    SyncOutbox.household_id == conn.household_id,
                    SyncOutbox.connection_id == conn.id,
                    SyncOutbox.op == "delete",
                )
            )
            .scalars()
            .all()
        )
        for payload in pending_delete_payloads:
            rid = (payload or {}).get("remote_id")
            if rid:
                linked_remote_ids.add(str(rid).strip())
        cat_to_user = _build_category_user_map(conn.config_json)

        adapter = resolver(conn)
        list_detailed = getattr(adapter, "list_chores_detailed", None)
        list_statuses = getattr(adapter, "list_statuses", None)

        detailed_chores: list[dict[str, Any]] = []
        remote_statuses: dict[str, str] = {}
        try:
            if callable(list_detailed):
                detailed_chores = list_detailed(after=status_after, before=before)
                remote_statuses = {
                    str(c["remote_id"]): str(c["status"])
                    for c in detailed_chores
                    if c.get("remote_id") and c.get("status")
                }
            elif callable(list_statuses) and links:
                remote_statuses = list_statuses(after=status_after, before=before)
            else:
                continue
        except BoardAuthError as exc:
            logger.warning(
                "Auth circuit breaker tripped during inbound pull for %s: %s",
                conn.id,
                exc,
            )
            conn.auth_state = "needs_reauth"
            continue
        except Exception as exc:
            logger.warning("Inbound pull error for %s: %s", conn.id, exc)
            continue

        for link in links:
            if remote_statuses.get(link.remote_id) != "complete":
                continue
            task = db.execute(
                select(Task).where(
                    Task.household_id == conn.household_id,
                    Task.id == link.local_task_id,
                )
            ).scalar_one_or_none()
            if task is None or task.status == "done":
                continue
            task.status = "done"
            task.updated_at = current
            task.payload_hash = compute_task_payload_hash(
                title=task.title,
                notes=task.notes,
                status=task.status,
                due_date=task.due_date,
                due_time=task.due_time,
                list_id=task.list_id,
                assignee_id=task.assignee_id,
                visibility=task.visibility,
                urgency=task.urgency,
                importance=task.importance,
            )
            link.last_hash = task.payload_hash
            link.last_synced = current
            updated_count += 1

        # Import new unlinked open chores assigned to a mapped profile (today onward).
        if detailed_chores and cat_to_user:
            for chore in detailed_chores:
                remote_id = str(chore.get("remote_id", "")).strip()
                title = str(chore.get("title", "")).strip()
                status = str(chore.get("status", "")).strip()
                cat_id = chore.get("category_id")
                due_date_str = chore.get("due_date")
                if not remote_id or not title or remote_id in linked_remote_ids:
                    continue
                if status == "complete" or cat_id is None:
                    continue
                mapped_user_id = cat_to_user.get(str(cat_id))
                if mapped_user_id is None:
                    continue
                if due_date_str and str(due_date_str)[:10] < after:
                    continue

                due_date = _parse_iso_date(due_date_str)
                due_time = _parse_iso_time(chore.get("due_time"))
                payload_hash = compute_task_payload_hash(
                    title=title,
                    notes="",
                    status="open",
                    due_date=due_date,
                    due_time=due_time,
                    list_id=None,
                    assignee_id=mapped_user_id,
                    visibility="household",
                    urgency=0,
                    importance=0,
                )
                new_task = Task(
                    household_id=conn.household_id,
                    owner_id=mapped_user_id,
                    assignee_id=mapped_user_id,
                    visibility="household",
                    title=title,
                    notes="",
                    status="open",
                    due_date=due_date,
                    due_time=due_time,
                    payload_hash=payload_hash,
                    updated_at=current,
                )
                db.add(new_task)
                db.flush()
                db.add(
                    ExternalLink(
                        household_id=conn.household_id,
                        connection_id=conn.id,
                        provider=conn.provider,
                        local_task_id=new_task.id,
                        remote_id=remote_id,
                        last_hash=payload_hash,
                        last_synced=current,
                    )
                )
                linked_remote_ids.add(remote_id)
                updated_count += 1

    db.commit()
    return updated_count


def run_forever(*, poll_interval: float = 5.0, inbound_interval: float = 30.0) -> None:
    """Poll sync_outbox indefinitely (run with single replica for Skylight safety)."""
    factory = get_session_factory()
    last_inbound = 0.0
    logger.info(
        "Starting OpenTick sync-worker (poll_interval=%.1fs, inbound_interval=%.1fs)",
        poll_interval,
        inbound_interval,
    )
    while True:
        try:
            with factory() as db:
                try:
                    result = process_outbox_batch(db)
                    if result.claimed > 0:
                        logger.info("Processed outbox batch: %s", result)
                except Exception:
                    db.rollback()
                    logger.exception("Unhandled error in process_outbox_batch")

                try:
                    pushed = dispatch_due_notifications(db)
                    if pushed > 0:
                        logger.info("Dispatched %d Web Push notification(s)", pushed)
                except Exception:
                    db.rollback()
                    logger.exception("Unhandled error in dispatch_due_notifications")

                now_mono = time.monotonic()
                if now_mono - last_inbound >= inbound_interval:
                    try:
                        pulled = pull_inbound_completions(db)
                        if pulled > 0:
                            logger.info("Pulled %d inbound update(s) from Skylight", pulled)
                    except Exception:
                        db.rollback()
                        logger.exception("Unhandled error in pull_inbound_completions")
                    last_inbound = now_mono
        except Exception:
            logger.exception("Unhandled error in sync-worker loop")
        time.sleep(poll_interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_forever()
