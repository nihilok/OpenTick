import datetime as dt
import io

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy.orm import Session

from app.models import Household, HouseholdMember, User
from app.security import hash_password


def _seed_couple(db: Session) -> None:
    hh = Household(name="Tracker Home")
    alice = User(
        email="alice-tt@example.com",
        display_name="Alice",
        password_hash=hash_password("pw123456"),
    )
    bob = User(
        email="bob-tt@example.com",
        display_name="Bob",
        password_hash=hash_password("pw123456"),
    )
    db.add_all([hh, alice, bob])
    db.flush()
    db.add_all(
        [
            HouseholdMember(household_id=hh.id, user_id=alice.id, role="owner"),
            HouseholdMember(household_id=hh.id, user_id=bob.id, role="member"),
        ]
    )
    db.commit()


def _login(client: TestClient, email: str) -> dict[str, str]:
    res = client.post("/auth/login", json={"email": email, "password": "pw123456"})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_time_tracker_privacy_crud_and_month_total(client: TestClient, db_session: Session) -> None:
    _seed_couple(db_session)
    alice = _login(client, "alice-tt@example.com")
    bob = _login(client, "bob-tt@example.com")

    priv = client.post(
        "/time-trackers",
        json={"name": "Overtime", "visibility": "private", "colour": "#2d5a4c"},
        headers=alice,
    )
    assert priv.status_code == 201
    tracker_id = priv.json()["id"]

    # Bob cannot see or access Alice's private tracker
    assert client.get("/time-trackers", headers=bob).json() == []
    assert client.get(f"/time-trackers/{tracker_id}/entries", headers=bob).status_code == 404

    # Upsert today's entry and check month_total
    today = dt.date.today().isoformat()
    r1 = client.put(
        f"/time-trackers/{tracker_id}/entries/{today}",
        json={"hours": 2.5, "note": "Deploy fix"},
        headers=alice,
    )
    assert r1.status_code == 200
    assert r1.json()["hours"] == 2.5

    listed = client.get("/time-trackers", headers=alice).json()
    assert listed[0]["month_total"] == 2.5

    # Setting hours=0 and empty note deletes the entry
    cleared = client.put(
        f"/time-trackers/{tracker_id}/entries/{today}",
        json={"hours": 0, "note": ""},
        headers=alice,
    )
    assert cleared.status_code == 200
    assert cleared.json() is None
    assert client.get("/time-trackers", headers=alice).json()[0]["month_total"] == 0.0

    # Delete tracker cascades cleanly
    assert client.delete(f"/time-trackers/{tracker_id}", headers=alice).status_code == 204
    assert client.get("/time-trackers", headers=alice).json() == []


def test_time_tracker_bulk_import_and_exports(client: TestClient, db_session: Session) -> None:
    _seed_couple(db_session)
    alice = _login(client, "alice-tt@example.com")
    bob = _login(client, "bob-tt@example.com")

    shared = client.post(
        "/time-trackers",
        json={"name": "Shared Project", "visibility": "household"},
        headers=alice,
    )
    assert shared.status_code == 201
    tracker_id = shared.json()["id"]

    # Bob can view household tracker, but cannot mutate it
    assert len(client.get("/time-trackers", headers=bob).json()) == 1
    assert (
        client.put(
            f"/time-trackers/{tracker_id}/entries/2026-11-02",
            json={"hours": 1},
            headers=bob,
        ).status_code
        == 403
    )

    # Bulk fill Mon 2026-11-02 .. Sun 2026-11-08 skipping weekends -> 5 days
    bulk = client.post(
        f"/time-trackers/{tracker_id}/entries/bulk",
        json={
            "start_date": "2026-11-02",
            "end_date": "2026-11-08",
            "hours": 1.5,
            "note": "Sprint",
            "skip_weekends": True,
        },
        headers=alice,
    )
    assert bulk.status_code == 200
    assert bulk.json()["updated_days"] == 5

    # Import JSON entry (overtime-tracker backup shape)
    imp = client.post(
        f"/time-trackers/{tracker_id}/entries/import",
        json=[{"date": "2026-11-09", "hours": 2.0, "note": "Imported"}],
        headers=alice,
    )
    assert imp.status_code == 200
    assert imp.json()["imported_count"] == 1

    # JSON export includes all 6 entries
    exp_json = client.get(f"/time-trackers/{tracker_id}/export.json", headers=bob)
    assert exp_json.status_code == 200
    assert len(exp_json.json()) == 6

    # XLSX export produces a valid workbook with TOTAL = 9.5
    exp_xlsx = client.get(
        f"/time-trackers/{tracker_id}/export.xlsx?start=2026-11-01&end=2026-11-30&label=November%202026",
        headers=bob,
    )
    assert exp_xlsx.status_code == 200
    assert (
        exp_xlsx.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    wb = load_workbook(io.BytesIO(exp_xlsx.content))
    ws = wb.active
    assert ws is not None
    assert ws["A1"].value == "Shared Project Report - November 2026"
    assert ws.cell(row=ws.max_row, column=2).value == "TOTAL"
    assert ws.cell(row=ws.max_row, column=3).value == 9.5
