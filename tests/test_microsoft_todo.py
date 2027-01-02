import datetime as dt
import json
import time
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.adapters.base import BoardAuthError
from app.adapters.microsoft_todo import MicrosoftToDoAdapter
from app.adapters.ms_todo_auth import (
    load_or_refresh_ms_todo_tokens,
    save_ms_todo_tokens,
)
from app.models import (
    ExternalLink,
    Household,
    HouseholdMember,
    IntegrationConnection,
    Task,
    TaskList,
    User,
)
from app.security import hash_password
from app.worker import pull_task_adapter_updates


def _seed_ms_household(db: Session) -> tuple[Household, User, TaskList, IntegrationConnection]:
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
        provider="microsoft_todo",
        secret_ref="MS_TODO_CLIENT_ID",
        config_json={
            "remote_list_id": "ms-list-1",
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


def test_ms_todo_token_refresh_roundtrip(tmp_path: Path) -> None:
    token_file = tmp_path / "ms_todo_token.json"
    now = time.time()
    save_ms_todo_tokens(
        token_file,
        access_token="old-token",
        refresh_token="refresh-xyz",
        expires_at=now - 10,
    )
    refreshed = load_or_refresh_ms_todo_tokens(
        token_file,
        client_id="cid",
        now=now,
        refresh_fn=lambda rt: {
            "access_token": f"new-from-{rt}",
            "refresh_token": "refresh-2",
            "expires_at": now + 3600,
        },
    )
    assert refreshed["access_token"] == "new-from-refresh-xyz"
    loaded = load_or_refresh_ms_todo_tokens(
        token_file,
        client_id="cid",
        now=now,
    )
    assert loaded["access_token"] == "new-from-refresh-xyz"


def test_ms_todo_adapter_outbound_and_lists() -> None:
    seen: list[tuple[str, str, dict[str, object] | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8")) if request.content else None
        seen.append((request.method, request.url.path, body))
        if request.method == "GET" and request.url.path.endswith("/me/todo/lists"):
            return httpx.Response(
                200,
                json={"value": [{"id": "ms-list-1", "displayName": "Reminders"}]},
            )
        if request.method == "POST":
            return httpx.Response(201, json={"id": "ms-task-1"})
        if request.method == "PATCH":
            return httpx.Response(200, json={"id": "ms-task-1"})
        if request.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(404)

    adapter = MicrosoftToDoAdapter(
        config_json={"remote_list_id": "ms-list-1"},
        token_loader=lambda: "fake-ms-token",
        transport=httpx.MockTransport(handler),
    )

    assert adapter.list_lists() == [{"id": "ms-list-1", "title": "Reminders"}]

    created_id = adapter.upsert(
        {
            "title": "Pick up parcel",
            "notes": "Post office",
            "status": "open",
            "due_date": "2027-01-04",
            "due_time": "17:30",
            "importance": 1,
        }
    )
    assert created_id == "ms-task-1"
    assert seen[-1][0] == "POST"
    assert seen[-1][2] == {
        "title": "Pick up parcel",
        "body": {"contentType": "text", "content": "Post office"},
        "status": "notStarted",
        "importance": "high",
        "dueDateTime": {"dateTime": "2027-01-04T17:30:00.0000000", "timeZone": "UTC"},
        "isReminderOn": True,
        "reminderDateTime": {"dateTime": "2027-01-04T17:30:00.0000000", "timeZone": "UTC"},
    }

    adapter.complete("ms-task-1")
    assert seen[-1][2] == {"status": "completed"}

    adapter.delete("ms-task-1")
    assert seen[-1][0] == "DELETE"


def test_ms_todo_delta_pull_persists_link_and_handles_removed(db_session: Session) -> None:
    hh, _user, _inbox, conn = _seed_ms_household(db_session)
    page_counter = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if page_counter["n"] == 0 and url.endswith("/tasks/delta"):
            page_counter["n"] += 1
            return httpx.Response(
                200,
                json={
                    "value": [
                        {
                            "id": "ms-1",
                            "title": "Water plants",
                            "body": {"contentType": "text", "content": "Lounge"},
                            "status": "notStarted",
                            "dueDateTime": {
                                "dateTime": "2027-01-05T09:00:00.0000000",
                                "timeZone": "UTC",
                            },
                            "lastModifiedDateTime": "2027-01-02T15:00:00Z",
                        }
                    ],
                    "@odata.nextLink": "https://graph.microsoft.com/v1.0/me/todo/lists/ms-list-1/tasks/delta?page=2",
                },
            )
        if "page=2" in url:
            return httpx.Response(
                200,
                json={
                    "value": [],
                    "@odata.deltaLink": "https://graph.microsoft.com/v1.0/me/todo/lists/ms-list-1/tasks/delta?token=abc",
                },
            )
        if "token=abc" in url:
            return httpx.Response(
                200,
                json={
                    "value": [{"id": "ms-1", "@removed": {"reason": "deleted"}}],
                    "@odata.deltaLink": "https://graph.microsoft.com/v1.0/me/todo/lists/ms-list-1/tasks/delta?token=def",
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    count1 = pull_task_adapter_updates(
        db_session,
        pull_resolver=lambda c: MicrosoftToDoAdapter(
            config_json=c.config_json or {},
            token_loader=lambda: "tok",
            transport=transport,
        ),
    )
    assert count1 == 1

    task = db_session.execute(select(Task).where(Task.household_id == hh.id)).scalar_one()
    assert task.title == "Water plants"
    assert task.due_date == dt.date(2027, 1, 5)
    assert task.due_time == dt.time(9, 0)
    assert task.visibility == "private"

    db_session.refresh(conn)
    assert conn.config_json["delta_link"].endswith("token=abc")

    # Second delta pull receives @removed and deletes local task + link
    count2 = pull_task_adapter_updates(
        db_session,
        pull_resolver=lambda c: MicrosoftToDoAdapter(
            config_json=c.config_json or {},
            token_loader=lambda: "tok",
            transport=transport,
        ),
    )
    assert count2 == 1
    assert db_session.execute(select(Task)).scalars().all() == []
    assert db_session.execute(select(ExternalLink)).scalars().all() == []
    db_session.refresh(conn)
    assert conn.config_json["delta_link"].endswith("token=def")


def test_ms_todo_falls_back_to_reminder_datetime() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "value": [
                    {
                        "id": "ms-rem-1",
                        "title": "Buy milk",
                        "status": "notStarted",
                        "isReminderOn": True,
                        "reminderDateTime": {
                            "dateTime": "2027-01-03T16:00:00.0000000",
                            "timeZone": "UTC",
                        },
                    }
                ]
            },
        )

    adapter = MicrosoftToDoAdapter(
        config_json={"remote_list_id": "ms-list-1"},
        token_loader=lambda: "tok",
        transport=httpx.MockTransport(handler),
    )
    items = adapter.pull_changes()
    assert len(items) == 1
    assert items[0].due_date == dt.date(2027, 1, 3)
    assert items[0].due_time == dt.time(16, 0)


def test_ms_todo_adapter_auth_error() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "InvalidAuthenticationToken"})

    adapter = MicrosoftToDoAdapter(
        config_json={"remote_list_id": "ms-list-1"},
        token_loader=lambda: "expired",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(BoardAuthError):
        adapter.list_lists()
