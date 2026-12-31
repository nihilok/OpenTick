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


def test_skylight_adapter_uses_pyskylight_contract_and_handles_auth_error(
    monkeypatch: Any,
) -> None:
    from app.adapters.skylight import SkylightAdapter

    calls: list[tuple[str, Any]] = []

    class FakeClient:
        def list_frames(self) -> list[dict[str, str]]:
            return [{"id": "frame-42"}]

        def create_chore(
            self,
            frame_id: str,
            summary: str,
            *,
            start: str | None = None,
            category_id: str | None = None,
        ) -> dict[str, str]:
            calls.append(("create", (frame_id, summary, start, category_id)))
            return {"id": "chore-99"}

        def update_chore(self, frame_id: str, chore_id: str, **fields: Any) -> dict[str, str]:
            calls.append(("update", (frame_id, chore_id, fields)))
            return {"id": chore_id}

        def complete_chore(self, frame_id: str, chore_id: str, *, status: str = "complete") -> None:
            calls.append(("complete", (frame_id, chore_id, status)))

        def delete_chore(self, frame_id: str, chore_id: str) -> None:
            calls.append(("delete", (frame_id, chore_id)))

    monkeypatch.setenv("TEST_SKY_SECRET", "user@example.com:p@ss:with:colons")
    adapter = SkylightAdapter(
        secret_ref="TEST_SKY_SECRET",
        config_json={"user_category_map": {"u1": "cat-1"}},
        client_factory=lambda email, pw: (
            calls.append(("login", (email, pw))) or FakeClient()  # type: ignore[func-returns-value]
        ),
    )

    rid = adapter.upsert({"title": "Bins", "due_date": "2026-12-30", "assignee_id": "u1"})
    assert rid == "chore-99"
    adapter.upsert({"title": "Recycling", "due_date": "2026-12-31"}, remote_id=rid)
    adapter.complete(rid)
    adapter.delete(rid)

    assert calls[0] == ("login", ("user@example.com", "p@ss:with:colons"))
    assert calls[1] == ("create", ("frame-42", "Bins", "2026-12-30", "cat-1"))
    assert calls[2] == (
        "update",
        ("frame-42", "chore-99", {"summary": "Recycling", "start": "2026-12-31"}),
    )
    assert calls[3] == ("complete", ("frame-42", "chore-99", "complete"))
    assert calls[4] == ("delete", ("frame-42", "chore-99"))

    class SkylightAuthError(Exception):
        pass

    class BadAuthClient:
        def list_frames(self) -> list[dict[str, str]]:
            return [{"id": "frame-42"}]

        def delete_chore(self, frame_id: str, chore_id: str) -> None:
            raise SkylightAuthError("401")

    bad_adapter = SkylightAdapter(
        secret_ref="TEST_SKY_SECRET",
        config_json={},
        client_factory=lambda _e, _p: BadAuthClient(),
    )
    try:
        bad_adapter.delete("chore-99")
    except BoardAuthError:
        pass
    else:
        raise AssertionError("Expected BoardAuthError")


def test_skylight_mfa_form_extract_and_token_refresh(tmp_path: Any) -> None:
    from app.adapters.skylight_auth import (
        _extract_form,
        load_or_refresh_token_payload,
        save_credentials_file,
    )

    sample_html = """
    <html><body>
      <form action="/auth/mfa_challenge/verify" method="post">
        <input type="hidden" name="authenticity_token" value="csrf-123" />
        <input type="text" name="otp_code" autocomplete="one-time-code" />
      </form>
    </body></html>
    """
    action, hidden, field = _extract_form(
        sample_html, "https://app.ourskylight.com/auth/mfa_challenge/new"
    )
    assert action == "https://app.ourskylight.com/auth/mfa_challenge/verify"
    assert hidden == {"authenticity_token": "csrf-123"}
    assert field == "otp_code"

    token_file = tmp_path / "skylight_token.json"
    save_credentials_file(
        token_file,
        access_token="old-access",
        refresh_token="refresh-1",
        expires_at=1000.0,
    )
    assert (token_file.stat().st_mode & 0o777) == 0o600

    # Valid (not expired) -> returns cached token without calling refresh
    cached = load_or_refresh_token_payload(
        token_file,
        now=500.0,
        refresh_fn=lambda _rt: (_ for _ in ()).throw(AssertionError("Should not refresh")),
    )
    assert cached["access_token"] == "old-access"

    # Expired -> calls refresh and persists new token
    refreshed = load_or_refresh_token_payload(
        token_file,
        now=990.0,
        refresh_fn=lambda rt: {
            "access_token": f"new-from-{rt}",
            "refresh_token": "refresh-2",
            "expires_at": 5000.0,
        },
    )
    assert refreshed["access_token"] == "new-from-refresh-1"

    reloaded = load_or_refresh_token_payload(token_file, now=1200.0)
    assert reloaded["access_token"] == "new-from-refresh-1"
    assert reloaded["refresh_token"] == "refresh-2"


def test_pull_inbound_completions_marks_task_done_without_echo(db_session: Session) -> None:
    from app.worker import pull_inbound_completions

    hh, _user, task, conn = _seed_task_and_connection(db_session)
    now = dt.datetime(2026, 12, 28, 12, 0, tzinfo=dt.UTC)
    link = ExternalLink(
        household_id=hh.id,
        connection_id=conn.id,
        provider="skylight",
        local_task_id=task.id,
        remote_id="sky-42",
        last_hash="h1",
        last_synced=now,
    )
    db_session.add(link)
    db_session.commit()

    class _StatusAdapter(RecordingAdapter):
        def list_statuses(self, *, after: str, before: str) -> dict[str, str]:
            return {"sky-42": "complete"}

    updated = pull_inbound_completions(
        db_session,
        adapter_resolver=lambda _c: _StatusAdapter(),
        now=now,
    )
    assert updated == 1
    db_session.refresh(task)
    db_session.refresh(link)
    assert task.status == "done"
    assert link.last_hash == task.payload_hash
    # No echo row inserted into sync_outbox
    assert db_session.execute(select(SyncOutbox)).all() == []


def test_gcal_adapter_and_token_refresh_offline(tmp_path: Any, monkeypatch: Any) -> None:
    import httpx

    from app.adapters.gcal_auth import (
        extract_code_from_redirect_or_raw,
        load_or_refresh_gcal_tokens,
        save_gcal_tokens,
    )
    from app.adapters.google_calendar import GoogleCalendarAdapter

    assert (
        extract_code_from_redirect_or_raw(
            "http://127.0.0.1:8765/callback?code=abc123&state=xyz",
            expected_state="xyz",
        )
        == "abc123"
    )

    token_file = tmp_path / "gcal_token.json"
    save_gcal_tokens(
        token_file,
        access_token="gcal-old",
        refresh_token="gcal-refresh",
        expires_at=100.0,
    )
    refreshed = load_or_refresh_gcal_tokens(
        token_file,
        client_id="cid",
        client_secret="csec",
        now=200.0,
        refresh_fn=lambda rt: {
            "access_token": f"new-{rt}",
            "refresh_token": rt,
            "expires_at": 9999999999.0,
        },
    )
    assert refreshed["access_token"] == "new-gcal-refresh"

    requests_seen: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests_seen.append((request.method, str(request.url)))
        if request.method == "POST":
            return httpx.Response(200, json={"id": "evt-1"})
        if request.method == "PATCH":
            return httpx.Response(200, json={"id": "evt-1"})
        if request.method == "DELETE":
            return httpx.Response(204)
        return httpx.Response(404)

    monkeypatch.setenv("GCAL_CLIENT_ID", "cid")
    monkeypatch.setenv("GCAL_CLIENT_SECRET", "csec")
    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = GoogleCalendarAdapter(token_path=token_file, http_client=client)

    evt_id = adapter.upsert({"id": "t1", "title": "Dentist", "due_date": "2026-12-30"})
    assert evt_id == "evt-1"
    adapter.upsert({"id": "t1", "title": "Dentist 2pm", "due_date": "2026-12-30"}, remote_id=evt_id)
    adapter.complete(evt_id)
    adapter.delete(evt_id)
    assert [m for m, _ in requests_seen] == ["POST", "PATCH", "PATCH", "DELETE"]


def test_gcal_push_tasks_gated_by_default_and_list_events(
    db_session: Session, tmp_path: Any, monkeypatch: Any
) -> None:
    import httpx

    from app.adapters.gcal_auth import save_gcal_tokens
    from app.adapters.google_calendar import GoogleCalendarAdapter
    from app.sync_outbox import enqueue_outbox_for_connections

    hh = Household(name="GCal Home")
    user = User(email="g@example.com", display_name="G")
    db_session.add_all([hh, user])
    db_session.flush()
    task = Task(household_id=hh.id, owner_id=user.id, title="No GCal push", payload_hash="h1")
    gcal_conn = IntegrationConnection(
        household_id=hh.id,
        provider="google_calendar",
        secret_ref="GCAL_CLIENT_ID",
        config_json={"calendar_id": "primary"},
        enabled=True,
        auth_state="ok",
    )
    db_session.add_all([task, gcal_conn])
    db_session.commit()

    # Default push_tasks is false -> nothing enqueued
    enqueued = enqueue_outbox_for_connections(
        db_session,
        household_id=hh.id,
        entity_id=task.id,
        op="upsert",
        payload_hash="h1",
        payload_json={"id": str(task.id)},
    )
    assert enqueued == 0

    # When opted in with push_tasks=true -> enqueues cleanly
    gcal_conn.config_json = {"calendar_id": "primary", "push_tasks": True}
    db_session.commit()
    enqueued = enqueue_outbox_for_connections(
        db_session,
        household_id=hh.id,
        entity_id=task.id,
        op="upsert",
        payload_hash="h1",
        payload_json={"id": str(task.id)},
    )
    assert enqueued == 1

    # list_events parses all-day & timed events and skips cancelled
    token_file = tmp_path / "gcal.json"
    save_gcal_tokens(token_file, access_token="tok", refresh_token="r", expires_at=9999999999.0)
    monkeypatch.setenv("GCAL_CLIENT_ID", "cid")
    monkeypatch.setenv("GCAL_CLIENT_SECRET", "csec")

    def handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": "e1",
                        "summary": "School trip",
                        "start": {"date": "2026-12-29"},
                        "end": {"date": "2026-12-30"},
                        "location": "Museum",
                    },
                    {
                        "id": "e2",
                        "summary": "Dentist",
                        "start": {"dateTime": "2026-12-30T14:00:00Z"},
                        "end": {"dateTime": "2026-12-30T15:00:00Z"},
                    },
                    {"id": "e3", "status": "cancelled", "summary": "Ignore"},
                ]
            },
        )

    adapter = GoogleCalendarAdapter(
        token_path=token_file,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    events = adapter.list_events(after="2026-12-28", before="2027-01-11")
    assert [e["id"] for e in events] == ["e1", "e2"]
    assert events[0]["all_day"] is True
    assert events[0]["location"] == "Museum"
    assert events[1]["all_day"] is False


def test_gcal_list_calendars_and_url_encoded_calendar_id(tmp_path: Any, monkeypatch: Any) -> None:
    import httpx

    from app.adapters.gcal_auth import save_gcal_tokens
    from app.adapters.google_calendar import GoogleCalendarAdapter

    token_file = tmp_path / "gcal.json"
    save_gcal_tokens(token_file, access_token="tok", refresh_token="r", expires_at=9999999999.0)
    monkeypatch.setenv("GCAL_CLIENT_ID", "cid")
    monkeypatch.setenv("GCAL_CLIENT_SECRET", "csec")

    urls_seen: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        urls_seen.append(str(req.url))
        if req.url.path.endswith("/users/me/calendarList"):
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "family@group.calendar.google.com",
                            "summary": "Family",
                            "backgroundColor": "#9fc6e7",
                        },
                        {
                            "id": "user@example.com",
                            "summary": "Personal",
                            "backgroundColor": "#16a765",
                            "primary": True,
                        },
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "items": [
                    {
                        "id": "fam-1",
                        "summary": "Soccer practice",
                        "start": {"dateTime": "2026-12-30T17:00:00Z"},
                        "end": {"dateTime": "2026-12-30T18:00:00Z"},
                    }
                ]
            },
        )

    adapter = GoogleCalendarAdapter(
        token_path=token_file,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )
    calendars = adapter.list_calendars()
    assert [c["id"] for c in calendars] == [
        "user@example.com",
        "family@group.calendar.google.com",
    ]
    assert calendars[0]["primary"] is True
    assert calendars[1]["background_color"] == "#9fc6e7"

    events = adapter.list_events(
        after="2026-12-28",
        before="2027-01-11",
        calendar_id="family@group.calendar.google.com",
    )
    assert events[0]["calendar_id"] == "family@group.calendar.google.com"
    assert "family%40group.calendar.google.com/events" in urls_seen[1]


def test_calendar_selection_endpoints_merge_multiple_calendars(
    client: Any, db_session: Session, monkeypatch: Any
) -> None:
    from app.adapters.google_calendar import GoogleCalendarAdapter
    from app.models import HouseholdMember
    from app.security import hash_password

    hh = Household(name="Cal Select Home")
    user = User(
        email="cal@example.com",
        display_name="Cal",
        password_hash=hash_password("pw123456"),
    )
    db_session.add_all([hh, user])
    db_session.flush()
    db_session.add(HouseholdMember(household_id=hh.id, user_id=user.id, role="owner"))
    db_session.add(
        IntegrationConnection(
            household_id=hh.id,
            provider="google_calendar",
            secret_ref="GCAL_CLIENT_ID",
            config_json={"calendar_id": "primary"},
            enabled=True,
            auth_state="ok",
        )
    )
    db_session.commit()

    def fake_list_calendars(self: GoogleCalendarAdapter) -> list[dict[str, Any]]:
        return [
            {
                "id": "me@example.com",
                "summary": "Personal",
                "background_color": "#16a765",
                "primary": True,
            },
            {
                "id": "family@group.calendar.google.com",
                "summary": "Family",
                "background_color": "#9fc6e7",
                "primary": False,
            },
        ]

    def fake_list_events(
        self: GoogleCalendarAdapter,
        *,
        after: str,
        before: str,
        calendar_id: str | None = None,
    ) -> list[dict[str, Any]]:
        if calendar_id in {"primary", "me@example.com"}:
            return [
                {
                    "id": "p1",
                    "summary": "Standup",
                    "start": "2026-12-30T09:00:00Z",
                    "end": "2026-12-30T09:15:00Z",
                    "all_day": False,
                    "calendar_id": calendar_id,
                }
            ]
        return [
            {
                "id": "f1",
                "summary": "Family dinner",
                "start": "2026-12-30T18:00:00Z",
                "end": "2026-12-30T19:00:00Z",
                "all_day": False,
                "calendar_id": calendar_id or "",
            }
        ]

    monkeypatch.setattr(GoogleCalendarAdapter, "list_calendars", fake_list_calendars)
    monkeypatch.setattr(GoogleCalendarAdapter, "list_events", fake_list_events)

    login = client.post("/auth/login", json={"email": "cal@example.com", "password": "pw123456"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    r_cals = client.get("/calendar/calendars", headers=headers)
    assert r_cals.status_code == 200
    assert [(c["id"], c["selected"]) for c in r_cals.json()] == [
        ("me@example.com", True),
        ("family@group.calendar.google.com", False),
    ]

    r_put = client.put(
        "/calendar/calendars",
        headers=headers,
        json={"calendar_ids": ["me@example.com", "family@group.calendar.google.com"]},
    )
    assert r_put.status_code == 200
    assert r_put.json()["calendar_ids"] == [
        "me@example.com",
        "family@group.calendar.google.com",
    ]

    r_events = client.get(
        "/calendar/events?after=2026-12-29&before=2026-12-31",
        headers=headers,
    )
    assert r_events.status_code == 200
    body = r_events.json()
    assert [e["id"] for e in body] == ["p1", "f1"]
    assert body[1]["calendar_name"] == "Family"
    assert body[1]["calendar_color"] == "#9fc6e7"
