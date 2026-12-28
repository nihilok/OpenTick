import datetime as dt
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.base import BoardAdapter, BoardAuthError
from app.adapters.skylight import resolve_adapter
from app.config import get_settings
from app.db import get_session_factory
from app.models import ExternalLink, IntegrationConnection, SyncOutbox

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

        existing_link = db.execute(
            select(ExternalLink).where(
                ExternalLink.household_id == item.household_id,
                ExternalLink.connection_id == conn.id,
                ExternalLink.local_task_id == item.entity_id,
            )
        ).scalar_one_or_none()

        try:
            adapter = resolver(conn)
            if item.op == "upsert":
                remote_id = adapter.upsert(
                    item.payload_json,
                    remote_id=existing_link.remote_id if existing_link is not None else None,
                )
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
            elif item.op == "complete":
                if existing_link is not None:
                    adapter.complete(existing_link.remote_id)
                    existing_link.last_hash = item.payload_hash
                    existing_link.last_synced = current
            elif item.op == "delete" and existing_link is not None:
                adapter.delete(existing_link.remote_id)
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


def run_forever(*, poll_interval: float = 5.0) -> None:
    """Poll sync_outbox indefinitely (run with single replica for Skylight safety)."""
    factory = get_session_factory()
    logger.info("Starting OpenTick sync-worker (poll_interval=%.1fs)", poll_interval)
    while True:
        with factory() as db:
            result = process_outbox_batch(db)
            if result.claimed > 0:
                logger.info("Processed outbox batch: %s", result)
        time.sleep(poll_interval)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    run_forever()
