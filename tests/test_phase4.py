import csv
import io

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Household, HouseholdMember, IntegrationConnection, SyncOutbox, User
from app.security import hash_password

_HEADER = [
    "Folder Name",
    "List Name",
    "Title",
    "Kind",
    "Tags",
    "Content",
    "Is Check list",
    "Start Date",
    "Due Date",
    "Reminder",
    "Repeat",
    "Priority",
    "Status",
    "Created Time",
    "Completed Time",
    "Order",
    "Timezone",
    "Is All Day",
    "Is Floating",
    "Column Name",
    "Column Order",
    "View Mode",
    "taskId",
    "parentId",
    "projectKind",
]


def _build_sample_csv() -> str:
    buf = io.StringIO()
    buf.write('"Date: 2026-12-28+0000"\n')
    buf.write('"Version: 7.2"\n')
    buf.write('"Status: \n0 Normal\n-1 Abandoned \n2 Completed"\n')
    writer = csv.writer(buf, quoting=csv.QUOTE_ALL)
    writer.writerow(_HEADER)
    writer.writerow(
        [
            "",
            "💻Work",
            "Ship feature",
            "TEXT",
            "dev,backend",
            "Line 1\rLine 2",
            "N",
            "2026-06-22T08:00:00+0000",
            "2026-06-22T08:00:00+0000",
            "PT0S",
            "",
            "5",
            "0",
            "2026-06-17T15:01:12+0000",
            "",
            "-1",
            "Europe/London",
            "false",
            "false",
            "Not Sectioned",
            "-1",
            "kanban",
            "1",
            "",
            "TASK",
        ]
    )
    writer.writerow(
        [
            "",
            "🏠Home",
            "BST all-day task",
            "CHECKLIST",
            "home",
            "▪Item A\r▪Item B",
            "Y",
            "2025-06-01T23:00:00+0000",
            "2025-06-01T23:00:00+0000",
            "",
            "",
            "3",
            "2",
            "2025-06-02T06:31:27+0000",
            "2025-06-12T14:20:11+0000",
            "-2",
            "Europe/London",
            "true",
            "false",
            "Not Sectioned",
            "-1",
            "kanban",
            "2",
            "",
            "TASK",
        ]
    )
    writer.writerow(
        [
            "",
            "🏠Home",
            "Dropped idea",
            "TEXT",
            "",
            "",
            "N",
            "",
            "",
            "",
            "",
            "1",
            "-1",
            "2025-01-01T00:00:00+0000",
            "",
            "-3",
            "Europe/London",
            "false",
            "false",
            "Not Sectioned",
            "-1",
            "kanban",
            "3",
            "",
            "TASK",
        ]
    )
    writer.writerow(
        [
            "",
            "🏠Home",
            "",
            "TEXT",
            "",
            "",
            "N",
            "",
            "",
            "",
            "",
            "0",
            "0",
            "2025-01-01T00:00:00+0000",
            "",
            "-4",
            "Europe/London",
            "false",
            "false",
            "Not Sectioned",
            "-1",
            "kanban",
            "4",
            "",
            "TASK",
        ]
    )
    return buf.getvalue()


SAMPLE_TICKTICK_CSV = _build_sample_csv()


def _login(client: TestClient, email: str, password: str = "pw-123456") -> dict[str, str]:
    resp = client.post("/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _seed_couple(db: Session) -> tuple[Household, User, User]:
    hh = Household(name="Home")
    a = User(
        email="alice@example.com",
        display_name="Alice",
        password_hash=hash_password("pw-123456"),
    )
    b = User(
        email="bob@example.com",
        display_name="Bob",
        password_hash=hash_password("pw-123456"),
    )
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


def test_ticktick_csv_dry_run_import_and_idempotency(
    client: TestClient, db_session: Session
) -> None:
    _seed_couple(db_session)
    alice = _login(client, "alice@example.com")

    def _upload(dry_run: bool) -> dict[str, object]:
        resp = client.post(
            "/imports/ticktick-csv",
            params={"dry_run": str(dry_run).lower()},
            files={
                "file": (
                    "ticktick.csv",
                    io.BytesIO(SAMPLE_TICKTICK_CSV.encode("utf-8")),
                    "text/csv",
                )
            },
            headers=alice,
        )
        assert resp.status_code == 200, resp.text
        return resp.json()  # type: ignore[no-any-return]

    preview = _upload(dry_run=True)
    assert preview["dry_run"] is True
    assert preview["total_rows"] == 4
    assert preview["created_tasks"] == 3
    assert preview["skipped_tasks"] == 1
    assert preview["created_lists"] == 2
    assert preview["created_tags"] == 3
    assert client.get("/tasks", headers=alice).json() == []
    assert client.get("/lists", headers=alice).json() == []

    imported = _upload(dry_run=False)
    assert imported["dry_run"] is False
    assert imported["created_tasks"] == 3
    assert imported["skipped_tasks"] == 1

    tasks = {t["title"]: t for t in client.get("/tasks", headers=alice).json()}
    assert set(tasks) == {"Ship feature", "BST all-day task", "Dropped idea"}

    ship = tasks["Ship feature"]
    assert ship["status"] == "open"
    assert ship["eisenhower_quadrant"] == "Q1"
    assert ship["notes"] == "Line 1\nLine 2"
    assert ship["due_date"] == "2026-06-22"
    assert len(ship["tag_ids"]) == 2

    bst = tasks["BST all-day task"]
    assert bst["status"] == "done"
    assert bst["eisenhower_quadrant"] == "Q2"
    # 2025-06-01T23:00:00+0000 in Europe/London (BST) == 2025-06-02
    assert bst["due_date"] == "2025-06-02"
    assert bst["notes"] == "▪Item A\n▪Item B"

    dropped = tasks["Dropped idea"]
    assert dropped["status"] == "archived"

    # Re-import is completely idempotent
    second = _upload(dry_run=False)
    assert second["created_tasks"] == 0
    assert second["skipped_tasks"] == 4
    assert second["created_lists"] == 0
    assert second["created_tags"] == 0


def test_integrations_api_owner_guard_secret_redaction_and_sync_202(
    client: TestClient, db_session: Session
) -> None:
    hh, _a, _b = _seed_couple(db_session)
    conn = IntegrationConnection(
        household_id=hh.id,
        provider="skylight",
        secret_ref="SKYLIGHT_HOME_SECRET",
        config_json={"frame_id": "frame-1"},
        enabled=True,
        auth_state="ok",
    )
    db_session.add(conn)
    db_session.flush()
    db_session.add(
        SyncOutbox(
            household_id=hh.id,
            connection_id=conn.id,
            entity_id=hh.id,
            op="upsert",
            payload_hash="abc",
        )
    )
    db_session.commit()

    alice = _login(client, "alice@example.com")
    bob = _login(client, "bob@example.com")

    listed = client.get("/integrations", headers=bob)
    assert listed.status_code == 200
    body = listed.json()
    assert len(body) == 1
    assert "secret_ref" not in body[0]
    assert body[0]["has_secret_ref"] is True
    assert body[0]["auth_state"] == "ok"

    # Member cannot PATCH integration settings
    assert (
        client.patch(
            f"/integrations/{conn.id}",
            json={"enabled": False},
            headers=bob,
        ).status_code
        == 403
    )

    # Owner can disable & re-enable
    disabled = client.patch(
        f"/integrations/{conn.id}",
        json={"enabled": False, "config_json": {"frame_id": "frame-2"}},
        headers=alice,
    )
    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False
    assert disabled.json()["auth_state"] == "disabled"
    assert disabled.json()["config_json"] == {"frame_id": "frame-2"}

    # Trigger sync returns 202 Accepted with pending outbox count
    sync = client.post(f"/integrations/{conn.id}/sync", headers=bob)
    assert sync.status_code == 202
    assert sync.json() == {
        "connection_id": str(conn.id),
        "status": "accepted",
        "pending_outbox_count": 1,
    }
