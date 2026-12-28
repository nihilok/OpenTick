import datetime as dt
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import dialect as pg_dialect
from sqlalchemy.orm import Session

from app.adapters.base import BoardAuthError, NullBoardAdapter
from app.adapters.skylight import resolve_adapter
from app.models import (
    ExternalLink,
    Household,
    IntegrationConnection,
    SyncOutbox,
    Task,
    User,
)
from app.worker import build_claim_query, process_outbox_batch


class RecordingAdapter:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        rid = remote_id or f"rem-{payload['id']}"
        self.calls.append(("upsert", rid))
        return rid

    def complete(self, remote_id: str) -> None:
        self.calls.append(("complete", remote_id))

    def delete(self, remote_id: str) -> None:
        self.calls.append(("delete", remote_id))


class FailingAuthAdapter:
    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        raise BoardAuthError("401 Unauthorized")

    def complete(self, remote_id: str) -> None:
        raise BoardAuthError("401 Unauthorized")

    def delete(self, remote_id: str) -> None:
        raise BoardAuthError("401 Unauthorized")


class FlakyAdapter:
    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        raise RuntimeError("temporary network timeout")

    def complete(self, remote_id: str) -> None:
        raise RuntimeError("temporary network timeout")

    def delete(self, remote_id: str) -> None:
        raise RuntimeError("temporary network timeout")


def _seed_task_and_connection(
    db: Session,
) -> tuple[Household, User, Task, IntegrationConnection]:
    hh = Household(name="Home")
    user = User(email="alice@example.com", display_name="Alice")
    db.add_all([hh, user])
    db.flush()
    task = Task(
        household_id=hh.id,
        owner_id=user.id,
        title="Sync chore",
        payload_hash="h1",
    )
    conn = IntegrationConnection(
        household_id=hh.id,
        provider="skylight",
        secret_ref="SKYLIGHT_HOME_SECRET",
        enabled=True,
        auth_state="ok",
    )
    db.add_all([task, conn])
    db.commit()
    return hh, user, task, conn


def test_skylight_disabled_resolves_null_board_adapter() -> None:
    adapter = resolve_adapter(
        "skylight",
        secret_ref="SKYLIGHT_HOME_SECRET",
        config_json={},
        skylight_enabled=False,
    )
    assert isinstance(adapter, NullBoardAdapter)
    remote_id = adapter.upsert({"id": "task-1"})
    assert remote_id == "noop:task-1"
    adapter.complete(remote_id)
    adapter.delete(remote_id)


def test_worker_upsert_complete_and_delete_lifecycle(db_session: Session) -> None:
    hh, _user, task, conn = _seed_task_and_connection(db_session)
    adapter = RecordingAdapter()
    now = dt.datetime(2026, 12, 28, 12, 0, tzinfo=dt.UTC)

    # 1. upsert creates ExternalLink and removes outbox row
    db_session.add(
        SyncOutbox(
            household_id=hh.id,
            connection_id=conn.id,
            entity_id=task.id,
            op="upsert",
            payload_hash="h1",
            payload_json={"id": str(task.id), "title": task.title},
            next_attempt_at=now,
        )
    )
    db_session.commit()
    res1 = process_outbox_batch(db_session, adapter_resolver=lambda _c: adapter, now=now)
    assert res1.succeeded == 1
    link = db_session.execute(select(ExternalLink)).scalar_one()
    assert link.remote_id == f"rem-{task.id}"
    assert db_session.execute(select(SyncOutbox)).all() == []

    # 2. complete calls adapter.complete and updates hash
    db_session.add(
        SyncOutbox(
            household_id=hh.id,
            connection_id=conn.id,
            entity_id=task.id,
            op="complete",
            payload_hash="h2",
            next_attempt_at=now,
        )
    )
    db_session.commit()
    res2 = process_outbox_batch(db_session, adapter_resolver=lambda _c: adapter, now=now)
    assert res2.succeeded == 1
    db_session.refresh(link)
    assert link.last_hash == "h2"

    # 3. delete calls adapter.delete and removes ExternalLink
    db_session.add(
        SyncOutbox(
            household_id=hh.id,
            connection_id=conn.id,
            entity_id=task.id,
            op="delete",
            payload_hash="h2",
            next_attempt_at=now,
        )
    )
    db_session.commit()
    res3 = process_outbox_batch(db_session, adapter_resolver=lambda _c: adapter, now=now)
    assert res3.succeeded == 1
    assert db_session.execute(select(ExternalLink)).all() == []
    assert [c[0] for c in adapter.calls] == ["upsert", "complete", "delete"]


def test_board_auth_error_trips_circuit_breaker_without_retry_storm(db_session: Session) -> None:
    hh, _user, task, conn = _seed_task_and_connection(db_session)
    now = dt.datetime(2026, 12, 28, 12, 0, tzinfo=dt.UTC)
    db_session.add(
        SyncOutbox(
            household_id=hh.id,
            connection_id=conn.id,
            entity_id=task.id,
            op="upsert",
            payload_hash="h1",
            payload_json={"id": str(task.id)},
            next_attempt_at=now,
        )
    )
    db_session.commit()

    # First run trips circuit breaker
    res1 = process_outbox_batch(
        db_session, adapter_resolver=lambda _c: FailingAuthAdapter(), now=now
    )
    assert res1.auth_tripped == 1
    db_session.refresh(conn)
    assert conn.auth_state == "needs_reauth"

    # Second run skips immediately without calling adapter again
    calls = 0

    def _boom(_c: IntegrationConnection) -> FailingAuthAdapter:
        nonlocal calls
        calls += 1
        return FailingAuthAdapter()

    res2 = process_outbox_batch(db_session, adapter_resolver=_boom, now=now)
    assert res2.skipped == 1
    assert res2.auth_tripped == 0
    assert calls == 0


def test_transient_error_backs_off_with_attempts_increment(db_session: Session) -> None:
    hh, _user, task, conn = _seed_task_and_connection(db_session)
    now = dt.datetime(2026, 12, 28, 12, 0, tzinfo=dt.UTC)
    item = SyncOutbox(
        household_id=hh.id,
        connection_id=conn.id,
        entity_id=task.id,
        op="upsert",
        payload_hash="h1",
        payload_json={"id": str(task.id)},
        next_attempt_at=now,
    )
    db_session.add(item)
    db_session.commit()

    res = process_outbox_batch(db_session, adapter_resolver=lambda _c: FlakyAdapter(), now=now)
    assert res.retried == 1
    db_session.refresh(item)
    assert item.attempts == 1
    assert item.locked_at is None
    assert item.next_attempt_at.replace(tzinfo=dt.UTC) > now


def test_pg_claim_query_uses_skip_locked() -> None:
    stmt: Any = build_claim_query(dt.datetime(2026, 12, 28, 12, 0, tzinfo=dt.UTC))
    compiled = str(stmt.compile(dialect=pg_dialect()))  # type: ignore[no-untyped-call]
    assert "FOR UPDATE SKIP LOCKED" in compiled
