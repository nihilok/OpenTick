import datetime as dt
import json

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.base import BoardAuthError, RemoteTask, TaskPullAdapter
from app.adapters.google_tasks import GoogleTasksAdapter
from app.models import (
    ExternalLink,
    Household,
    HouseholdMember,
    IntegrationConnection,
    SyncOutbox,
    Task,
    TaskList,
    User,
)
from app.security import hash_password
from app.worker import pull_task_adapter_updates


class _FakePullAdapter:
    def __init__(
        self,
        tasks: list[RemoteTask] | None = None,
        *,
        error: Exception | None = None,
    ) -> None:
        self._tasks = tasks or []
        self._error = error

    def list_lists(self) -> list[dict[str, str]]:
        return [{"id": "list-1", "title": "My Tasks"}]

    def pull_changes(self, *, updated_since: dt.datetime | None = None) -> list[RemoteTask]:
        if self._error is not None:
            raise self._error
        return list(self._tasks)


def _seed_household(
    db: Session,
) -> tuple[Household, User, TaskList, IntegrationConnection]:
    hh = Household(name="Home", timezone="Europe/London")
    user = User(
        email="mike@example.com",
        display_name="Mike",
        password_hash=hash_password("pw"),
        is_active=True,
    )
    db.add_all([hh, user])
    db.flush()
    db.add(HouseholdMember(household_id=hh.id, user_id=user.id, role="owner"))
    inbox = TaskList(
        household_id=hh.id,
        owner_id=user.id,
        name="Inbox",
        visibility="household",
    )
    db.add(inbox)
    db.flush()
    conn = IntegrationConnection(
        household_id=hh.id,
        provider="google_tasks",
        secret_ref="GCAL_CLIENT_ID",
        config_json={
            "remote_list_id": "list-1",
            "local_list_id": str(inbox.id),
            "default_owner_id": str(user.id),
            "default_visibility": "private",
        },
        enabled=True,
        auth_state="ok",
    )
    db.add(conn)
    db.commit()
    return hh, user, inbox, conn


def test_google_tasks_adapter_outbound_and_lists() -> None:
    seen: list[tuple[str, str, dict[str, object] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        seen.append((request.method, request.url.path, body))
        if request.method == "GET" and request.url.path.endswith("/users/@me/lists"):
            return httpx.Response(200, json={"items": [{"id": "l1", "title": "My Tasks"}]})
        if request.method == "POST":
            return httpx.Response(200, json={"id": "gt-123"})
        if request.method == "PATCH":
            return httpx.Response(200, json={"id": "gt-123"})
        if request.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(404)

    adapter = GoogleTasksAdapter(
        config_json={"remote_list_id": "l1"},
        token_loader=lambda: "fake-token",
        transport=httpx.MockTransport(handler),
    )

    assert adapter.list_lists() == [{"id": "l1", "title": "My Tasks"}]

    created_id = adapter.upsert(
        {
            "title": "Buy milk",
            "notes": "2L semi-skimmed",
            "status": "open",
            "due_date": "2027-01-03",
        }
    )
    assert created_id == "gt-123"
    assert seen[-1][0] == "POST"
    assert seen[-1][2] == {
        "title": "Buy milk",
        "notes": "2L semi-skimmed",
        "status": "needsAction",
        "due": "2027-01-03T00:00:00.000Z",
    }

    assert adapter.upsert({"title": "Buy oat milk", "status": "open"}, remote_id="gt-123") == (
        "gt-123"
    )
    assert seen[-1][0] == "PATCH"

    adapter.complete("gt-123")
    assert seen[-1][2] == {"status": "completed"}

    adapter.delete("gt-123")
    assert seen[-1][0] == "DELETE"


def test_google_tasks_adapter_auth_error() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid_token"})

    adapter = GoogleTasksAdapter(
        token_loader=lambda: "expired",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(BoardAuthError):
        adapter.list_lists()


def test_worker_pull_create_echo_preserve_due_time_and_delete(db_session: Session) -> None:
    hh, _user, inbox, conn = _seed_household(db_session)
    due = dt.date(2027, 1, 5)
    now = dt.datetime(2027, 1, 2, 16, 0, tzinfo=dt.UTC)

    # 1. Inbound create defaults to private visibility and Inbox list.
    remote_item = RemoteTask(
        remote_id="gt-1",
        title="Call dentist",
        notes="Morning appointment",
        due_date=due,
        completed=False,
        updated_at=now,
    )
    adapter = _FakePullAdapter([remote_item])
    count = pull_task_adapter_updates(
        db_session,
        pull_resolver=lambda _c: adapter,
        now=now,
    )
    assert count == 1

    task = db_session.execute(select(Task).where(Task.household_id == hh.id)).scalar_one()
    assert task.title == "Call dentist"
    assert task.visibility == "private"
    assert task.list_id == inbox.id
    assert task.due_date == due
    assert task.due_time is None

    # No echo row enqueued to sync_outbox.
    assert db_session.execute(select(SyncOutbox)).scalars().all() == []

    # 2. Second pull with identical payload is a no-op (echo prevention).
    count2 = pull_task_adapter_updates(
        db_session,
        pull_resolver=lambda _c: adapter,
        now=now + dt.timedelta(minutes=1),
    )
    assert count2 == 0

    # 3. Preserve local due_time when Google Tasks omits time-of-day on unchanged due_date.
    task.due_time = dt.time(17, 0)
    db_session.commit()
    updated_remote = RemoteTask(
        remote_id="gt-1",
        title="Call dentist (confirmed)",
        notes="Morning appointment",
        due_date=due,
        completed=False,
        updated_at=now + dt.timedelta(minutes=2),
    )
    adapter2: TaskPullAdapter = _FakePullAdapter([updated_remote])
    count3 = pull_task_adapter_updates(
        db_session,
        pull_resolver=lambda _c: adapter2,
        now=now + dt.timedelta(minutes=2),
    )
    assert count3 == 1
    db_session.refresh(task)
    assert task.title == "Call dentist (confirmed)"
    assert task.due_time == dt.time(17, 0)

    # 4. Remote deletion deletes local task and ExternalLink (PRD decision #2).
    deleted_remote = RemoteTask(remote_id="gt-1", title="Call dentist", deleted=True)
    count4 = pull_task_adapter_updates(
        db_session,
        pull_resolver=lambda _c: _FakePullAdapter([deleted_remote]),
        now=now + dt.timedelta(minutes=3),
    )
    assert count4 == 1
    assert db_session.execute(select(Task)).scalars().all() == []
    assert db_session.execute(select(ExternalLink)).scalars().all() == []
    db_session.refresh(conn)
    assert "last_pull_at" in conn.config_json


def test_worker_pull_trips_auth_circuit_breaker(db_session: Session) -> None:
    _hh, _user, _inbox, conn = _seed_household(db_session)
    pull_task_adapter_updates(
        db_session,
        pull_resolver=lambda _c: _FakePullAdapter(error=BoardAuthError("401")),
    )
    db_session.refresh(conn)
    assert conn.auth_state == "needs_reauth"


def test_worker_pull_skips_unlinked_completed_tasks(db_session: Session) -> None:
    hh, _user, _inbox, _conn = _seed_household(db_session)
    old_done = RemoteTask(
        remote_id="gt-old-done",
        title="Old task from 2016",
        completed=True,
    )
    pull_task_adapter_updates(
        db_session,
        pull_resolver=lambda _c: _FakePullAdapter([old_done]),
    )
    assert db_session.execute(select(Task).where(Task.household_id == hh.id)).scalars().all() == []
