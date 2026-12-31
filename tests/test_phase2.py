import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Household, HouseholdMember, IntegrationConnection, SyncOutbox, User
from app.security import hash_password
from app.sync_outbox import build_pg_task_update_returning_sql


def _login(client: TestClient, email: str, password: str = "pw-123456") -> dict[str, str]:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _seed_couple(db: Session) -> tuple[Household, User, User]:
    hh = Household(name="Home")
    a = User(
        email="alice@example.com", display_name="Alice", password_hash=hash_password("pw-123456")
    )
    b = User(email="bob@example.com", display_name="Bob", password_hash=hash_password("pw-123456"))
    db.add_all([hh, a, b])
    db.flush()
    db.add_all(
        [
            HouseholdMember(household_id=hh.id, user_id=a.id, role="owner"),
            HouseholdMember(household_id=hh.id, user_id=b.id, role="member"),
        ]
    )
    db.commit()
    return hh, a, b


def _seed_other_household(db: Session) -> tuple[Household, User]:
    hh = Household(name="Other Home")
    u = User(
        email="other@example.com", display_name="Other", password_hash=hash_password("pw-123456")
    )
    db.add_all([hh, u])
    db.flush()
    db.add(HouseholdMember(household_id=hh.id, user_id=u.id, role="owner"))
    db.commit()
    return hh, u


def test_lists_and_tags_household_uniqueness_and_privacy(
    client: TestClient, db_session: Session
) -> None:
    _seed_couple(db_session)
    _seed_other_household(db_session)

    alice = _login(client, "alice@example.com")
    bob = _login(client, "bob@example.com")
    other = _login(client, "other@example.com")

    # Identical list & tag names allowed in different households
    assert client.post("/lists", json={"name": "Groceries"}, headers=alice).status_code == 201
    assert client.post("/lists", json={"name": "Groceries"}, headers=other).status_code == 201
    assert client.post("/tags", json={"name": "errands"}, headers=alice).status_code == 201
    assert client.post("/tags", json={"name": "errands"}, headers=other).status_code == 201

    # Duplicates in same household return 409
    assert client.post("/lists", json={"name": "Groceries"}, headers=bob).status_code == 409
    assert client.post("/tags", json={"name": "errands"}, headers=bob).status_code == 409

    # Private list hidden from spouse
    assert (
        client.post(
            "/lists",
            json={"name": "Surprise", "visibility": "private"},
            headers=alice,
        ).status_code
        == 201
    )
    alice_names = {item["name"] for item in client.get("/lists", headers=alice).json()}
    bob_names = {item["name"] for item in client.get("/lists", headers=bob).json()}
    assert alice_names == {"Groceries", "Surprise"}
    assert bob_names == {"Groceries"}


def test_tasks_visibility_filters_and_generated_columns(
    client: TestClient, db_session: Session
) -> None:
    hh, _alice_user, _bob_user = _seed_couple(db_session)
    _seed_other_household(db_session)

    alice = _login(client, "alice@example.com")
    bob = _login(client, "bob@example.com")
    other = _login(client, "other@example.com")

    groceries = client.post("/lists", json={"name": "Groceries"}, headers=alice).json()
    tag = client.post("/tags", json={"name": "urgent"}, headers=alice).json()
    other_list = client.post("/lists", json={"name": "Other"}, headers=other).json()

    # Cross-household list_id rejected with 404
    assert (
        client.post(
            "/tasks",
            json={"title": "Bad ref", "list_id": other_list["id"]},
            headers=alice,
        ).status_code
        == 404
    )

    shared = client.post(
        "/tasks",
        json={
            "title": "Buy milk",
            "list_id": groceries["id"],
            "urgency": 1,
            "importance": 1,
            "due_date": "2026-12-30",
            "tag_ids": [tag["id"]],
        },
        headers=alice,
    )
    assert shared.status_code == 201, shared.text
    s_body = shared.json()
    assert s_body["household_id"] == str(hh.id)
    assert s_body["visibility"] == "household"
    assert s_body["eisenhower_quadrant"] == "Q1"
    assert s_body["priority_score"] == 3
    assert s_body["is_actionable"] is True
    assert s_body["tag_ids"] == [tag["id"]]

    private_task = client.post(
        "/tasks",
        json={"title": "Gift idea", "visibility": "private", "urgency": 0, "importance": 1},
        headers=alice,
    )
    assert private_task.status_code == 201
    p_id = private_task.json()["id"]
    assert private_task.json()["eisenhower_quadrant"] == "Q2"
    assert private_task.json()["priority_score"] == 1
    assert private_task.json()["is_actionable"] is False

    # Spouse sees household task, receives 404 for private task on GET/PATCH/DELETE
    bob_titles = {t["title"] for t in client.get("/tasks", headers=bob).json()}
    assert bob_titles == {"Buy milk"}
    assert client.get(f"/tasks/{p_id}", headers=bob).status_code == 404
    assert client.patch(f"/tasks/{p_id}", json={"title": "Peek"}, headers=bob).status_code == 404
    assert client.delete(f"/tasks/{p_id}", headers=bob).status_code == 404

    # Filters
    filtered = client.get(
        "/tasks",
        params={"list_id": groceries["id"], "status": "open", "due_date": "2026-12-30"},
        headers=bob,
    )
    assert filtered.status_code == 200
    assert [t["title"] for t in filtered.json()] == ["Buy milk"]


def test_task_outbox_enqueues_on_create_hash_diff_complete_and_delete(
    client: TestClient, db_session: Session
) -> None:
    hh, _a, _b = _seed_couple(db_session)
    db_session.add(
        IntegrationConnection(
            household_id=hh.id,
            provider="skylight",
            secret_ref="SKYLIGHT_HOME_SECRET",
            enabled=True,
        )
    )
    db_session.add(
        IntegrationConnection(
            household_id=hh.id,
            provider="google_calendar",
            secret_ref="GCAL_CLIENT_ID",
            enabled=False,
        )
    )
    db_session.commit()

    alice = _login(client, "alice@example.com")

    created = client.post("/tasks", json={"title": "Take out bins"}, headers=alice).json()
    task_id = uuid.UUID(created["id"])

    def _ops() -> list[str]:
        return list(
            db_session.execute(
                select(SyncOutbox.op)
                .where(SyncOutbox.entity_id == task_id)
                .order_by(SyncOutbox.id.asc())
            ).scalars()
        )

    assert _ops() == ["upsert"]

    # Same title -> unchanged payload_hash -> no new outbox row
    assert (
        client.patch(
            f"/tasks/{task_id}", json={"title": "Take out bins"}, headers=alice
        ).status_code
        == 200
    )
    assert _ops() == ["upsert"]

    # Changed title -> new upsert
    assert (
        client.patch(
            f"/tasks/{task_id}", json={"title": "Take out recycling"}, headers=alice
        ).status_code
        == 200
    )
    assert _ops() == ["upsert", "upsert"]

    # Transition to done -> complete
    assert (
        client.patch(f"/tasks/{task_id}", json={"status": "done"}, headers=alice).status_code == 200
    )
    assert _ops() == ["upsert", "upsert", "complete"]

    # Delete -> prunes stale upsert/complete rows and leaves only delete
    assert client.delete(f"/tasks/{task_id}", headers=alice).status_code == 204
    assert _ops() == ["delete"]


def test_matrix_buckets_and_privacy(client: TestClient, db_session: Session) -> None:
    _seed_couple(db_session)
    alice = _login(client, "alice@example.com")
    bob = _login(client, "bob@example.com")

    client.post("/tasks", json={"title": "Q1 item", "urgency": 1, "importance": 1}, headers=alice)
    client.post(
        "/tasks",
        json={"title": "Q2 private", "urgency": 0, "importance": 1, "visibility": "private"},
        headers=alice,
    )
    client.post("/tasks", json={"title": "Q3 item", "urgency": 1, "importance": 0}, headers=alice)
    client.post("/tasks", json={"title": "Q4 item", "urgency": 0, "importance": 0}, headers=alice)
    client.post(
        "/tasks",
        json={"title": "Done Q1", "urgency": 1, "importance": 1, "status": "done"},
        headers=alice,
    )

    alice_matrix = client.get("/matrix", headers=alice).json()
    assert [t["title"] for t in alice_matrix["Q1"]] == ["Q1 item"]
    assert [t["title"] for t in alice_matrix["Q2"]] == ["Q2 private"]
    assert [t["title"] for t in alice_matrix["Q3"]] == ["Q3 item"]
    assert [t["title"] for t in alice_matrix["Q4"]] == ["Q4 item"]

    bob_matrix = client.get("/matrix", headers=bob).json()
    assert bob_matrix["Q2"] == []
    assert [t["title"] for t in bob_matrix["Q1"]] == ["Q1 item"]


def test_pg18_returning_old_new_sql_helper() -> None:
    sql = build_pg_task_update_returning_sql(["title", "payload_hash", "updated_at"])
    assert "WITH (OLD AS before, NEW AS after)" in sql
    assert "INSERT INTO sync_outbox" in sql
    assert "c.old_hash IS DISTINCT FROM c.new_hash" in sql
    assert "c.visibility = 'household'" in sql


def test_private_task_never_enqueues_to_sync_outbox(
    client: TestClient, db_session: Session
) -> None:
    hh, _a, _b = _seed_couple(db_session)
    db_session.add(
        IntegrationConnection(
            household_id=hh.id,
            provider="skylight",
            secret_ref="SKYLIGHT_HOME_SECRET",
            enabled=True,
        )
    )
    db_session.commit()

    alice = _login(client, "alice@example.com")
    created = client.post(
        "/tasks",
        json={"title": "Private work note", "visibility": "private"},
        headers=alice,
    ).json()
    task_id = uuid.UUID(created["id"])

    client.patch(f"/tasks/{task_id}", json={"title": "Edited private note"}, headers=alice)
    client.delete(f"/tasks/{task_id}", headers=alice)

    rows = db_session.execute(select(SyncOutbox).where(SyncOutbox.entity_id == task_id)).all()
    assert rows == []


def test_lists_update_delete_and_inbox_default_order(
    client: TestClient, db_session: Session
) -> None:
    _seed_couple(db_session)
    _seed_other_household(db_session)

    alice = _login(client, "alice@example.com")
    bob = _login(client, "bob@example.com")
    other = _login(client, "other@example.com")

    work = client.post("/lists", json={"name": "Work", "colour": "#2f7d99"}, headers=alice).json()
    alpha = client.post("/lists", json={"name": "Alpha"}, headers=alice).json()
    inbox = client.post("/lists", json={"name": "Inbox"}, headers=alice).json()
    secret = client.post(
        "/lists",
        json={"name": "Secret", "visibility": "private"},
        headers=alice,
    ).json()

    # Inbox is always sorted first, followed alphabetically
    names = [item["name"] for item in client.get("/lists", headers=alice).json()]
    assert names == ["Inbox", "Alpha", "Secret", "Work"]

    # Update name/colour/visibility works
    updated = client.patch(
        f"/lists/{work['id']}",
        json={"name": "Job", "colour": "#d45a3d"},
        headers=alice,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Job"
    assert updated.json()["colour"] == "#d45a3d"

    # Duplicate name returns 409
    assert (
        client.patch(
            f"/lists/{work['id']}", json={"name": alpha["name"]}, headers=alice
        ).status_code
        == 409
    )

    # Privacy and household isolation return 404
    assert (
        client.patch(f"/lists/{secret['id']}", json={"name": "Peek"}, headers=bob).status_code
        == 404
    )
    assert client.delete(f"/lists/{secret['id']}", headers=bob).status_code == 404
    assert (
        client.patch(f"/lists/{work['id']}", json={"name": "Cross"}, headers=other).status_code
        == 404
    )
    assert client.delete(f"/lists/{work['id']}", headers=other).status_code == 404

    # Inbox cannot be renamed or deleted, but colour can change
    assert (
        client.patch(f"/lists/{inbox['id']}", json={"name": "General"}, headers=alice).status_code
        == 400
    )
    inbox_colour = client.patch(f"/lists/{inbox['id']}", json={"colour": "#3b8b5b"}, headers=alice)
    assert inbox_colour.status_code == 200
    assert inbox_colour.json()["colour"] == "#3b8b5b"
    assert client.delete(f"/lists/{inbox['id']}", headers=alice).status_code == 400

    # Deleting a list succeeds and moves its tasks back to Inbox
    task = client.post(
        "/tasks",
        json={"title": "Report", "list_id": work["id"]},
        headers=alice,
    ).json()
    assert client.delete(f"/lists/{work['id']}", headers=alice).status_code == 204
    fetched = client.get(f"/tasks/{task['id']}", headers=alice).json()
    assert fetched["list_id"] == inbox["id"]


def test_repeating_task_advances_due_date_on_complete(
    client: TestClient, db_session: Session
) -> None:
    import datetime as dt

    from app.recurrence import next_repeat_date

    # Pure helper checks
    assert next_repeat_date(
        dt.date(2026, 12, 30), {"freq": "daily"}, today=dt.date(2026, 12, 30)
    ) == dt.date(2026, 12, 31)
    assert next_repeat_date(
        dt.date(2026, 12, 20), {"freq": "daily"}, today=dt.date(2026, 12, 30)
    ) == dt.date(2026, 12, 31)
    assert next_repeat_date(
        dt.date(2026, 12, 30), {"freq": "weekly"}, today=dt.date(2026, 12, 30)
    ) == dt.date(2027, 1, 6)
    # 2026-12-30 is Wednesday (weekday 2). Next in Mon(0), Fri(4) is Friday 2027-01-01.
    assert next_repeat_date(
        dt.date(2026, 12, 30), {"freq": "weekdays", "days": [0, 4]}, today=dt.date(2026, 12, 30)
    ) == dt.date(2027, 1, 1)

    _seed_couple(db_session)
    alice = _login(client, "alice@example.com")

    today = dt.date.today()
    created = client.post(
        "/tasks",
        json={
            "title": "Take vitamins",
            "due_date": today.isoformat(),
            "due_time": "08:30:00",
            "repeat_rule": {"freq": "daily"},
        },
        headers=alice,
    )
    assert created.status_code == 201
    task = created.json()
    assert task["repeat_rule"] == {"freq": "daily", "days": []}

    # Completing a repeating task keeps it open and advances due_date to tomorrow
    done = client.patch(f"/tasks/{task['id']}", json={"status": "done"}, headers=alice)
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "open"
    assert body["due_date"] == (today + dt.timedelta(days=1)).isoformat()

    # Clearing repeat_rule allows normal completion
    cleared = client.patch(
        f"/tasks/{task['id']}",
        json={"repeat_rule": None, "status": "done"},
        headers=alice,
    )
    assert cleared.status_code == 200
    assert cleared.json()["repeat_rule"] is None
    assert cleared.json()["status"] == "done"


def test_list_tasks_sorted_by_due_date_nulls_first(client: TestClient, db_session: Session) -> None:
    import datetime as dt

    _seed_couple(db_session)
    alice = _login(client, "alice@example.com")

    client.post(
        "/tasks",
        json={"title": "Later", "due_date": (dt.date.today() + dt.timedelta(days=5)).isoformat()},
        headers=alice,
    )
    client.post(
        "/tasks",
        json={
            "title": "Soon PM",
            "due_date": (dt.date.today() + dt.timedelta(days=1)).isoformat(),
            "due_time": "17:00:00",
        },
        headers=alice,
    )
    client.post(
        "/tasks",
        json={
            "title": "Soon AM",
            "due_date": (dt.date.today() + dt.timedelta(days=1)).isoformat(),
            "due_time": "09:00:00",
        },
        headers=alice,
    )
    client.post("/tasks", json={"title": "No due date"}, headers=alice)

    res = client.get("/tasks", headers=alice)
    assert res.status_code == 200
    assert [t["title"] for t in res.json()] == ["No due date", "Soon AM", "Soon PM", "Later"]
