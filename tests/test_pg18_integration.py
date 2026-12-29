import datetime as dt
import os
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db import get_db
from app.main import create_app
from app.models import (
    ExternalLink,
    Household,
    HouseholdMember,
    IntegrationConnection,
    SyncOutbox,
    Tag,
    Task,
    TaskList,
    TaskTag,
    User,
)
from app.security import hash_password
from app.worker import claim_outbox_batch, process_outbox_batch

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
MIGRATION_FILES = sorted((Path(__file__).resolve().parent.parent / "migrations").glob("*.sql"))

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not TEST_DATABASE_URL,
        reason="TEST_DATABASE_URL not set; skipping PostgreSQL 18 integration tests",
    ),
]


class _StubAdapter:
    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        return remote_id or f"pg-{payload['id']}"

    def complete(self, remote_id: str) -> None:
        return None

    def delete(self, remote_id: str) -> None:
        return None


@pytest.fixture()
def pg_engine() -> Generator[Engine]:
    assert TEST_DATABASE_URL is not None
    engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
        for migration_file in MIGRATION_FILES:
            conn.execute(text(migration_file.read_text(encoding="utf-8")))
    yield engine
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    engine.dispose()


@pytest.fixture()
def pg_session(pg_engine: Engine) -> Generator[Session]:
    factory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)
    with factory() as session:
        yield session


@pytest.fixture()
def pg_client(pg_session: Session) -> Generator[TestClient]:
    app = create_app()

    def _override_get_db() -> Generator[Session]:
        yield pg_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield client


def test_pg18_migration_uuidv7_and_composite_fk_isolation(pg_session: Session) -> None:
    hh_a = Household(name="House A")
    hh_b = Household(name="House B")
    user_a = User(email="a@example.com", display_name="Alice")
    user_b = User(email="b@example.com", display_name="Bob")
    pg_session.add_all([hh_a, hh_b, user_a, user_b])
    pg_session.flush()

    # PG 18 uuidv7() generates version-7 UUIDs
    assert hh_a.id.version == 7
    assert user_a.id.version == 7

    list_a = TaskList(household_id=hh_a.id, owner_id=user_a.id, name="Shared")
    list_b = TaskList(household_id=hh_b.id, owner_id=user_b.id, name="Shared")
    pg_session.add_all([list_a, list_b])
    pg_session.commit()

    # Cross-household composite FK: task in House A referencing list in House B MUST fail
    bad_task = Task(
        household_id=hh_a.id,
        owner_id=user_a.id,
        list_id=list_b.id,
        title="Cross-household FK violation",
    )
    pg_session.add(bad_task)
    with pytest.raises(IntegrityError):
        pg_session.commit()
    pg_session.rollback()

    # Cross-household task_tags FK MUST fail
    task_a = Task(household_id=hh_a.id, owner_id=user_a.id, title="Task A")
    tag_b = Tag(household_id=hh_b.id, name="Tag B")
    pg_session.add_all([task_a, tag_b])
    pg_session.commit()

    pg_session.add(TaskTag(household_id=hh_a.id, task_id=task_a.id, tag_id=tag_b.id))
    with pytest.raises(IntegrityError):
        pg_session.commit()
    pg_session.rollback()


def test_pg18_returning_old_new_outbox_and_skip_locked(
    pg_client: TestClient,
    pg_engine: Engine,
    pg_session: Session,
) -> None:
    hh = Household(name="PG Home")
    alice = User(
        email="alice@example.com",
        display_name="Alice",
        password_hash=hash_password("pw-123456"),
    )
    pg_session.add_all([hh, alice])
    pg_session.flush()
    pg_session.add(HouseholdMember(household_id=hh.id, user_id=alice.id, role="owner"))
    conn = IntegrationConnection(
        household_id=hh.id,
        provider="skylight",
        secret_ref="SKYLIGHT_HOME_SECRET",
        enabled=True,
        auth_state="ok",
    )
    pg_session.add(conn)
    pg_session.commit()

    token = pg_client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "pw-123456"},
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = pg_client.post(
        "/tasks",
        json={
            "title": "Check PG18",
            "urgency": 1,
            "importance": 1,
            "due_date": "2026-12-30",
        },
        headers=headers,
    )
    assert created.status_code == 201, created.text
    task_id = created.json()["id"]
    assert created.json()["eisenhower_quadrant"] == "Q1"
    assert created.json()["priority_score"] == 3
    assert created.json()["is_actionable"] is True

    # Matrix queries STORED eisenhower_quadrant
    matrix = pg_client.get("/matrix", headers=headers)
    assert matrix.status_code == 200
    assert [t["id"] for t in matrix.json()["Q1"]] == [task_id]

    # Same title -> hash unchanged -> no extra outbox row via RETURNING WITH (OLD/NEW)
    pg_client.patch(f"/tasks/{task_id}", json={"title": "Check PG18"}, headers=headers)
    ops = list(
        pg_session.execute(select(SyncOutbox.op).order_by(SyncOutbox.id.asc())).scalars().all()
    )
    assert ops == ["upsert"]

    # Changed status -> complete op enqueued in 1 round-trip
    pg_client.patch(f"/tasks/{task_id}", json={"status": "done"}, headers=headers)
    ops = list(
        pg_session.execute(select(SyncOutbox.op).order_by(SyncOutbox.id.asc())).scalars().all()
    )
    assert ops == ["upsert", "complete"]

    # Concurrent FOR UPDATE SKIP LOCKED across two independent DB sessions
    factory = sessionmaker(bind=pg_engine, autoflush=False, expire_on_commit=False)
    now = dt.datetime.now(dt.UTC) + dt.timedelta(seconds=5)
    with factory() as s1, factory() as s2:
        first_claim = claim_outbox_batch(s1, limit=1, now=now)
        second_claim = claim_outbox_batch(s2, limit=1, now=now)
        assert len(first_claim) == 1
        assert len(second_claim) == 1
        assert first_claim[0].id != second_claim[0].id
        s1.rollback()
        s2.rollback()

    # Worker drains both rows and creates ExternalLink
    result = process_outbox_batch(
        pg_session,
        adapter_resolver=lambda _c: _StubAdapter(),
        now=now,
    )
    assert result.succeeded == 2
    assert pg_session.execute(select(ExternalLink)).scalar_one().remote_id == f"pg-{task_id}"
    assert pg_session.execute(select(SyncOutbox)).all() == []
