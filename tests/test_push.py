import datetime as dt
import json
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Household, HouseholdMember, PushSubscription, Task, User
from app.push import dispatch_due_notifications
from app.security import hash_password


def _seed_household_pair(db: Session) -> tuple[Household, User, User]:
    hh = Household(name="Home", timezone="Europe/London")
    owner = User(
        email="owner@example.com",
        password_hash=hash_password("secret-pass-123"),
        display_name="Owner",
    )
    spouse = User(
        email="spouse@example.com",
        password_hash=hash_password("secret-pass-456"),
        display_name="Spouse",
    )
    db.add_all([hh, owner, spouse])
    db.flush()
    db.add_all(
        [
            HouseholdMember(household_id=hh.id, user_id=owner.id, role="owner"),
            HouseholdMember(household_id=hh.id, user_id=spouse.id, role="member"),
        ]
    )
    db.commit()
    return hh, owner, spouse


def _login(client: TestClient, email: str, password: str) -> dict[str, str]:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_task_due_time_roundtrip_and_push_subscription(
    client: TestClient, db_session: Session
) -> None:
    _seed_household_pair(db_session)
    owner_headers = _login(client, "owner@example.com", "secret-pass-123")

    create_resp = client.post(
        "/tasks",
        headers=owner_headers,
        json={
            "title": "Put bins out",
            "due_date": "2026-12-29",
            "due_time": "19:30:00",
            "visibility": "household",
        },
    )
    assert create_resp.status_code == 201
    data = create_resp.json()
    assert data["due_date"] == "2026-12-29"
    assert data["due_time"] == "19:30:00"

    cfg_resp = client.get("/push/config", headers=owner_headers)
    assert cfg_resp.status_code == 200
    assert cfg_resp.json() == {"enabled": False, "vapid_public_key": ""}

    sub_payload: dict[str, Any] = {
        "endpoint": "https://push.example.com/sub/1",
        "keys": {"p256dh": "key-p256dh", "auth": "key-auth"},
    }
    sub_resp = client.post("/push/subscriptions", headers=owner_headers, json=sub_payload)
    assert sub_resp.status_code == 201
    sub_id = sub_resp.json()["id"]

    # Upserting same endpoint updates keys cleanly instead of duplicating.
    sub_payload["keys"]["auth"] = "key-auth-2"
    sub_resp2 = client.post("/push/subscriptions", headers=owner_headers, json=sub_payload)
    assert sub_resp2.status_code == 201
    assert sub_resp2.json()["id"] == sub_id

    del_resp = client.delete(
        "/push/subscriptions",
        headers=owner_headers,
        params={"endpoint": sub_payload["endpoint"]},
    )
    assert del_resp.status_code == 204
    assert db_session.execute(select(PushSubscription)).scalars().all() == []


def test_dispatch_due_notifications_respects_privacy_and_dedupes(db_session: Session) -> None:
    hh, owner, spouse = _seed_household_pair(db_session)
    db_session.add_all(
        [
            PushSubscription(
                household_id=hh.id,
                user_id=owner.id,
                endpoint="https://push.example.com/owner",
                p256dh="p1",
                auth="a1",
            ),
            PushSubscription(
                household_id=hh.id,
                user_id=spouse.id,
                endpoint="https://push.example.com/spouse",
                p256dh="p2",
                auth="a2",
            ),
        ]
    )
    due_private = Task(
        household_id=hh.id,
        owner_id=owner.id,
        visibility="private",
        title="Private med reminder",
        status="open",
        due_date=dt.date(2026, 12, 29),
        due_time=dt.time(9, 0),
    )
    future_task = Task(
        household_id=hh.id,
        owner_id=owner.id,
        visibility="household",
        title="Evening walk",
        status="open",
        due_date=dt.date(2026, 12, 29),
        due_time=dt.time(20, 0),
    )
    db_session.add_all([due_private, future_task])
    db_session.commit()

    sent: list[tuple[str, dict[str, Any]]] = []

    def fake_sender(sub_info: dict[str, Any], payload: str) -> None:
        sent.append((str(sub_info["endpoint"]), json.loads(payload)))

    now_utc = dt.datetime(2026, 12, 29, 9, 5, tzinfo=dt.UTC)
    count = dispatch_due_notifications(db_session, sender=fake_sender, now=now_utc)
    assert count == 1
    assert len(sent) == 1
    assert sent[0][0] == "https://push.example.com/owner"
    assert sent[0][1]["title"] == "Private med reminder"

    # Second run must not double-fire.
    count2 = dispatch_due_notifications(db_session, sender=fake_sender, now=now_utc)
    assert count2 == 0


def test_dispatch_prunes_expired_410_subscription(db_session: Session) -> None:
    hh, owner, _spouse = _seed_household_pair(db_session)
    db_session.add(
        PushSubscription(
            household_id=hh.id,
            user_id=owner.id,
            endpoint="https://push.example.com/gone",
            p256dh="p1",
            auth="a1",
        )
    )
    db_session.add(
        Task(
            household_id=hh.id,
            owner_id=owner.id,
            visibility="private",
            title="Test expired sub",
            status="open",
            due_date=dt.date(2026, 12, 29),
            due_time=dt.time(8, 0),
        )
    )
    db_session.commit()

    class FakeResp:
        status_code = 410

    class FakeExpiredError(Exception):
        response = FakeResp()

    def failing_sender(_sub_info: dict[str, Any], _payload: str) -> None:
        raise FakeExpiredError("Subscription expired")

    now_utc = dt.datetime(2026, 12, 29, 8, 5, tzinfo=dt.UTC)
    sent_count = dispatch_due_notifications(db_session, sender=failing_sender, now=now_utc)
    assert sent_count == 0
    assert db_session.execute(select(PushSubscription)).scalars().all() == []


def test_push_action_tokens_done_and_snooze(client: TestClient, db_session: Session) -> None:
    from app.push import sign_push_action_token

    hh, owner, _spouse = _seed_household_pair(db_session)
    task = Task(
        household_id=hh.id,
        owner_id=owner.id,
        visibility="private",
        title="Stretch",
        status="open",
        due_date=dt.date(2026, 12, 29),
        due_time=dt.time(11, 0),
        notified_at=dt.datetime(2026, 12, 29, 11, 0, tzinfo=dt.UTC),
    )
    db_session.add(task)
    db_session.commit()

    # Invalid token rejected.
    bad_resp = client.post("/push/action", json={"token": "not-valid"})
    assert bad_resp.status_code == 401

    # Snooze resets notified_at and advances due_time.
    snooze_tok = sign_push_action_token("snooze", task.id)
    snooze_resp = client.post("/push/action", json={"token": snooze_tok, "snooze_minutes": 15})
    assert snooze_resp.status_code == 200
    assert snooze_resp.json()["action"] == "snooze"
    db_session.refresh(task)
    assert task.notified_at is None
    assert task.status == "open"

    # Done marks task complete.
    done_tok = sign_push_action_token("done", task.id)
    done_resp = client.post("/push/action", json={"token": done_tok})
    assert done_resp.status_code == 200
    assert done_resp.json()["action"] == "done"
    db_session.refresh(task)
    assert task.status == "done"
