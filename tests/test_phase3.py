from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Household, HouseholdMember, User
from app.security import hash_password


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


def test_habits_private_by_default_and_spouse_isolation(
    client: TestClient, db_session: Session
) -> None:
    _seed_couple(db_session)
    alice = _login(client, "alice@example.com")
    bob = _login(client, "bob@example.com")

    created = client.post(
        "/habits",
        json={"name": "Journal", "kind": "positive", "target_type": "boolean"},
        headers=alice,
    )
    assert created.status_code == 201
    h = created.json()
    assert h["visibility"] == "private"
    h_id = h["id"]

    # Spouse cannot see or touch Alice's private habit (404)
    assert client.get("/habits", headers=bob).json() == []
    assert client.patch(f"/habits/{h_id}", json={"name": "Nope"}, headers=bob).status_code == 404
    assert client.delete(f"/habits/{h_id}", headers=bob).status_code == 404
    assert (
        client.post(
            f"/habits/{h_id}/logs",
            json={"log_date": "2026-12-20", "status": "done"},
            headers=bob,
        ).status_code
        == 404
    )
    assert client.get(f"/habits/{h_id}/stats", headers=bob).status_code == 404

    # Shared habit is visible to Bob, but mutations/logs/stats remain owner-only (403)
    shared = client.post(
        "/habits",
        json={"name": "Morning Walk", "visibility": "household"},
        headers=alice,
    ).json()
    s_id = shared["id"]
    assert [item["name"] for item in client.get("/habits", headers=bob).json()] == ["Morning Walk"]
    assert client.patch(f"/habits/{s_id}", json={"name": "Run"}, headers=bob).status_code == 403
    assert client.delete(f"/habits/{s_id}", headers=bob).status_code == 403
    assert (
        client.post(
            f"/habits/{s_id}/logs",
            json={"log_date": "2026-12-20", "status": "done"},
            headers=bob,
        ).status_code
        == 403
    )
    assert client.get(f"/habits/{s_id}/stats", headers=bob).status_code == 403


def test_habit_log_upsert_streaks_and_heatmap(client: TestClient, db_session: Session) -> None:
    _seed_couple(db_session)
    alice = _login(client, "alice@example.com")

    habit = client.post(
        "/habits",
        json={
            "name": "Hydrate",
            "kind": "positive",
            "target_type": "numeric",
            "target_value": "8",
        },
        headers=alice,
    ).json()
    h_id = habit["id"]

    # Upsert same date overwrites status/value
    r1 = client.post(
        f"/habits/{h_id}/logs",
        json={"log_date": "2026-12-20", "status": "missed", "value": "2"},
        headers=alice,
    )
    assert r1.status_code == 200
    r2 = client.post(
        f"/habits/{h_id}/logs",
        json={"log_date": "2026-12-20", "status": "done", "value": "8"},
        headers=alice,
    )
    assert r2.status_code == 200
    assert r2.json()["id"] == r1.json()["id"]
    assert r2.json()["status"] == "done"

    # Pattern: 20 done, 21 done, 22 missed, 23 done, 24 skipped, 25 done
    for d, st in [
        ("2026-12-21", "done"),
        ("2026-12-22", "missed"),
        ("2026-12-23", "done"),
        ("2026-12-24", "skipped"),
        ("2026-12-25", "done"),
    ]:
        assert (
            client.post(
                f"/habits/{h_id}/logs",
                json={"log_date": d, "status": st, "value": "8" if st == "done" else "0"},
                headers=alice,
            ).status_code
            == 200
        )

    stats = client.get(f"/habits/{h_id}/stats", params={"as_of": "2026-12-26"}, headers=alice)
    assert stats.status_code == 200
    body = stats.json()
    assert body["total_done"] == 4
    assert body["total_skipped"] == 1
    assert body["total_missed"] == 1
    assert body["completion_rate"] == 0.8
    assert body["longest_streak"] == 2
    # as_of=2026-12-26 (unlogged today) keeps streak through 25th (skipped 24th doesn't break)
    assert body["current_streak"] == 2
    assert len(body["heatmap"]) == 6
    assert body["heatmap"][0]["date"] == "2026-12-20"
    assert body["heatmap"][-1]["date"] == "2026-12-25"

    # Update & delete (editing reminders keeps streak intact)
    patched = client.patch(
        f"/habits/{h_id}",
        json={
            "name": "Drink Water",
            "frequency_config": {"type": "daily", "reminder_times": ["08:00", "20:00"]},
        },
        headers=alice,
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Drink Water"
    assert patched.json()["frequency_config"]["reminder_times"] == ["08:00", "20:00"]
    stats_after = client.get(
        f"/habits/{h_id}/stats", params={"as_of": "2026-12-26"}, headers=alice
    ).json()
    assert stats_after["current_streak"] == 2
    assert client.delete(f"/habits/{h_id}", headers=alice).status_code == 204
    assert client.get("/habits", headers=alice).json() == []
