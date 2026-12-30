import datetime as dt
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ExternalLink,
    Household,
    HouseholdMember,
    IntegrationConnection,
    SyncOutbox,
    Task,
    User,
)
from app.security import hash_password
from app.worker import pull_inbound_completions


class FakeDetailedAdapter:
    def __init__(self, chores: list[dict[str, Any]]) -> None:
        self._chores = chores

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        return remote_id or "unused"

    def complete(self, remote_id: str) -> None:
        pass

    def delete(self, remote_id: str) -> None:
        pass

    def list_chores_detailed(self, *, after: str, before: str) -> list[dict[str, Any]]:
        return self._chores


def test_pull_inbound_imports_open_mapped_chores_without_echo(db_session: Session) -> None:
    hh = Household(name="Home", timezone="Europe/London")
    mike = User(
        email="mike@example.com",
        password_hash=hash_password("pw-123456"),
        display_name="Mike",
    )
    db_session.add_all([hh, mike])
    db_session.flush()
    db_session.add(HouseholdMember(household_id=hh.id, user_id=mike.id, role="owner"))
    conn = IntegrationConnection(
        household_id=hh.id,
        provider="skylight",
        secret_ref="SKYLIGHT_SECRET",
        config_json={
            "frame_id": "5852800",
            "user_category_map": {str(mike.id): "25094031"},
        },
        enabled=True,
        auth_state="ok",
    )
    db_session.add(conn)
    db_session.commit()

    fake = FakeDetailedAdapter(
        [
            {
                "remote_id": "chore-1",
                "title": "Water plants",
                "status": "incomplete",
                "due_date": "2026-12-29",
                "due_time": "18:30",
                "category_id": "25094031",
            },
            {
                "remote_id": "chore-2",
                "title": "Already done",
                "status": "complete",
                "due_date": "2026-12-29",
                "due_time": None,
                "category_id": "25094031",
            },
            {
                "remote_id": "chore-3",
                "title": "Unmapped profile",
                "status": "incomplete",
                "due_date": "2026-12-29",
                "due_time": None,
                "category_id": "999999",
            },
        ]
    )

    now_utc = dt.datetime(2026, 12, 29, 10, 0, tzinfo=dt.UTC)
    count = pull_inbound_completions(
        db_session,
        adapter_resolver=lambda _conn: fake,
        now=now_utc,
    )
    assert count == 1

    tasks = list(db_session.execute(select(Task)).scalars().all())
    assert len(tasks) == 1
    assert tasks[0].title == "Water plants"
    assert tasks[0].owner_id == mike.id
    assert tasks[0].assignee_id == mike.id
    assert tasks[0].visibility == "household"
    assert tasks[0].due_date == dt.date(2026, 12, 29)
    assert tasks[0].due_time == dt.time(18, 30)

    links = list(db_session.execute(select(ExternalLink)).scalars().all())
    assert len(links) == 1
    assert links[0].remote_id == "chore-1"
    # Zero echo loops.
    assert db_session.execute(select(SyncOutbox)).scalars().all() == []

    # Idempotent on subsequent pull.
    count2 = pull_inbound_completions(
        db_session,
        adapter_resolver=lambda _conn: fake,
        now=now_utc,
    )
    assert count2 == 0
    assert len(db_session.execute(select(Task)).scalars().all()) == 1


def test_skylight_upsert_returns_detached_id_on_update() -> None:
    from app.adapters.skylight import SkylightAdapter

    class FakeClient:
        def update_chore(self, frame_id: str, remote_id: str, **fields: Any) -> dict[str, Any]:
            # Simulate Skylight detaching a recurring instance to a new ID.
            return {"data": {"id": "128542785"}}

    adapter = SkylightAdapter(
        secret_ref="SKYLIGHT_SECRET",
        config_json={"frame_id": "5852800"},
        client_factory=lambda _e, _p: FakeClient(),
    )
    import os

    os.environ["SKYLIGHT_SECRET"] = "test@example.com:pw"
    try:
        returned = adapter.upsert(
            {"title": "Empty the box", "due_date": "2027-01-02"},
            remote_id="116602542-2027-01-02",
        )
        assert returned == "128542785"
    finally:
        os.environ.pop("SKYLIGHT_SECRET", None)


def test_worker_skips_stale_upsert_for_deleted_task(db_session: Session) -> None:
    import uuid

    from app.worker import process_outbox_batch

    hh = Household(name="Home")
    db_session.add(hh)
    db_session.flush()
    conn = IntegrationConnection(
        household_id=hh.id,
        provider="skylight",
        secret_ref="SKYLIGHT_TEST",
        enabled=True,
        auth_state="ok",
    )
    db_session.add(conn)
    db_session.flush()

    deleted_task_id = uuid.uuid7()
    db_session.add(
        SyncOutbox(
            household_id=hh.id,
            connection_id=conn.id,
            entity_id=deleted_task_id,
            op="upsert",
            payload_hash="deadbeef",
            payload_json={"id": str(deleted_task_id), "title": "Ghost task"},
        )
    )
    db_session.commit()

    called = False

    class NeverUpsertAdapter:
        def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
            nonlocal called
            called = True
            return "should-not-create"

        def complete(self, remote_id: str) -> None:
            return None

        def delete(self, remote_id: str) -> None:
            return None

    res = process_outbox_batch(
        db_session,
        adapter_resolver=lambda _c: NeverUpsertAdapter(),
    )
    assert called is False
    assert res.skipped == 1
    assert db_session.execute(select(SyncOutbox)).scalars().all() == []


def test_delete_outbox_carries_remote_id_and_blocks_inbound_reimport(db_session: Session) -> None:
    import uuid

    from app.worker import process_outbox_batch

    hh = Household(name="Home")
    db_session.add(hh)
    db_session.flush()
    mike = User(email="mike-del@example.com", display_name="Mike", is_active=True)
    db_session.add(mike)
    db_session.flush()
    conn = IntegrationConnection(
        household_id=hh.id,
        provider="skylight",
        secret_ref="SKYLIGHT_TEST",
        config_json={"user_category_map": {str(mike.id): "cat-1"}},
        enabled=True,
        auth_state="ok",
    )
    db_session.add(conn)
    db_session.flush()

    deleted_task_id = uuid.uuid7()
    db_session.add(
        SyncOutbox(
            household_id=hh.id,
            connection_id=conn.id,
            entity_id=deleted_task_id,
            op="delete",
            payload_hash="deadbeef",
            payload_json={"id": str(deleted_task_id), "remote_id": "skylight-999"},
        )
    )
    db_session.commit()

    deleted_remote_ids: list[str] = []

    class DeleteFakeAdapter:
        def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
            return "unused"

        def complete(self, remote_id: str) -> None:
            return None

        def delete(self, remote_id: str) -> None:
            deleted_remote_ids.append(remote_id)

        def list_chores_detailed(self, *, after: str, before: str) -> list[dict[str, Any]]:
            return [
                {
                    "remote_id": "skylight-999",
                    "title": "Just deleted",
                    "status": "pending",
                    "due_date": dt.date.today().isoformat(),
                    "due_time": None,
                    "category_id": "cat-1",
                }
            ]

    fake = DeleteFakeAdapter()
    # Inbound pull must NOT re-import while delete is pending.
    imported = pull_inbound_completions(db_session, adapter_resolver=lambda _c: fake)
    assert imported == 0
    assert db_session.execute(select(Task)).scalars().all() == []

    # Outbox delete must call adapter.delete('skylight-999') even with no external_links row.
    res = process_outbox_batch(db_session, adapter_resolver=lambda _c: fake)
    assert res.succeeded == 1
    assert deleted_remote_ids == ["skylight-999"]
    assert db_session.execute(select(SyncOutbox)).scalars().all() == []
