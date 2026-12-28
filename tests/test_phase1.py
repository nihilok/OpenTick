import datetime as dt
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker
from typer.testing import CliRunner

from app import cli as cli_module
from app.models import Household, HouseholdMember, IntegrationConnection, SessionToken, User
from app.security import hash_password, hash_token

runner = CliRunner()


def _seed_household_and_user(
    db: Session,
    *,
    household_name: str,
    email: str,
    display_name: str,
    password: str = "correct-horse-battery-staple",
    role: str = "owner",
) -> tuple[Household, User]:
    hh = Household(name=household_name)
    user = User(email=email, display_name=display_name, password_hash=hash_password(password))
    db.add_all([hh, user])
    db.flush()
    db.add(HouseholdMember(household_id=hh.id, user_id=user.id, role=role))
    db.commit()
    return hh, user


def test_health_and_readiness(client: TestClient) -> None:
    assert client.get("/healthz").status_code == 200
    assert client.get("/healthz").json() == {"status": "ok"}

    ready = client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready"}


def test_register_is_not_mounted(client: TestClient) -> None:
    resp = client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": "secret", "display_name": "New"},
    )
    assert resp.status_code == 404


def test_login_me_logout_and_token_hashing(client: TestClient, db_session: Session) -> None:
    hh, user = _seed_household_and_user(
        db_session,
        household_name="Home",
        email="alice@example.com",
        display_name="Alice",
        role="owner",
    )

    login_resp = client.post(
        "/auth/login",
        json={"email": "alice@example.com", "password": "correct-horse-battery-staple"},
    )
    assert login_resp.status_code == 200
    raw_token = login_resp.json()["access_token"]

    stored = db_session.execute(
        select(SessionToken).where(SessionToken.user_id == user.id)
    ).scalar_one()
    assert stored.token_hash == hash_token(raw_token)
    assert stored.token_hash != raw_token.encode("utf-8")

    headers = {"Authorization": f"Bearer {raw_token}"}
    me_resp = client.get("/auth/me", headers=headers)
    assert me_resp.status_code == 200
    body = me_resp.json()
    assert body["user"]["email"] == "alice@example.com"
    assert body["household_id"] == str(hh.id)
    assert body["role"] == "owner"

    logout_resp = client.post("/auth/logout", headers=headers)
    assert logout_resp.status_code == 204
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_expired_token_rejected(client: TestClient, db_session: Session) -> None:
    hh, user = _seed_household_and_user(
        db_session,
        household_name="Home",
        email="bob@example.com",
        display_name="Bob",
    )
    raw_token = "expired-test-token"
    db_session.add(
        SessionToken(
            token_hash=hash_token(raw_token),
            user_id=user.id,
            household_id=hh.id,
            expires_at=dt.datetime.now(dt.UTC) - dt.timedelta(minutes=1),
        )
    )
    db_session.commit()

    resp = client.get("/auth/me", headers={"Authorization": f"Bearer {raw_token}"})
    assert resp.status_code == 401


def test_x_household_id_non_member_returns_403(client: TestClient, db_session: Session) -> None:
    _seed_household_and_user(
        db_session,
        household_name="House A",
        email="a@example.com",
        display_name="Alice",
    )
    hh_b, _ = _seed_household_and_user(
        db_session,
        household_name="House B",
        email="b@example.com",
        display_name="Bob",
    )

    login_resp = client.post(
        "/auth/login",
        json={"email": "a@example.com", "password": "correct-horse-battery-staple"},
    )
    raw_token = login_resp.json()["access_token"]

    resp = client.get(
        "/auth/me",
        headers={
            "Authorization": f"Bearer {raw_token}",
            "X-Household-Id": str(hh_b.id),
        },
    )
    assert resp.status_code == 403


def test_household_members_scoped(client: TestClient, db_session: Session) -> None:
    hh_a, _ = _seed_household_and_user(
        db_session,
        household_name="House A",
        email="a@example.com",
        display_name="Alice",
        role="owner",
    )
    spouse = User(
        email="spouse@example.com",
        display_name="Spouse",
        password_hash=hash_password("secret"),
    )
    db_session.add(spouse)
    db_session.flush()
    db_session.add(HouseholdMember(household_id=hh_a.id, user_id=spouse.id, role="member"))

    _seed_household_and_user(
        db_session,
        household_name="House B",
        email="other@example.com",
        display_name="Other",
    )
    db_session.commit()

    token = client.post(
        "/auth/login",
        json={"email": "a@example.com", "password": "correct-horse-battery-staple"},
    ).json()["access_token"]

    resp = client.get("/household/members", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    emails = {m["email"] for m in resp.json()}
    assert emails == {"a@example.com", "spouse@example.com"}


def test_cli_seed_commands(db_session: Session, monkeypatch: object) -> None:
    bind = db_session.get_bind()
    factory = sessionmaker(bind=bind, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(cli_module, "get_session_factory", lambda: factory)  # type: ignore[attr-defined]

    hh_res = runner.invoke(cli_module.cli, ["create-household", "--name", "CLI Home"])
    assert hh_res.exit_code == 0, hh_res.output
    hh_id = hh_res.output.strip()
    assert uuid.UUID(hh_id)

    user_res = runner.invoke(
        cli_module.cli,
        [
            "create-user",
            "--email",
            "cli@example.com",
            "--display-name",
            "CLI User",
            "--household-id",
            hh_id,
            "--password",
            "super-secret-pass",
            "--role",
            "owner",
        ],
    )
    assert user_res.exit_code == 0, user_res.output

    int_res = runner.invoke(
        cli_module.cli,
        [
            "seed-integration",
            "--household-id",
            hh_id,
            "--provider",
            "skylight",
            "--secret-ref",
            "SKYLIGHT_HOME_SECRET",
            "--config-json",
            '{"frame_id":"frame-1"}',
        ],
    )
    assert int_res.exit_code == 0, int_res.output

    conn = db_session.execute(
        select(IntegrationConnection).where(IntegrationConnection.household_id == uuid.UUID(hh_id))
    ).scalar_one()
    assert conn.provider == "skylight"
    assert conn.secret_ref == "SKYLIGHT_HOME_SECRET"
    assert conn.config_json == {"frame_id": "frame-1"}


def test_oauth2_token_endpoint_and_openapi_security_scheme(
    client: TestClient, db_session: Session
) -> None:
    _seed_household_and_user(
        db_session,
        household_name="Home",
        email="oauth@example.com",
        display_name="OAuth User",
    )
    resp = client.post(
        "/auth/token",
        data={"username": "oauth@example.com", "password": "correct-horse-battery-staple"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200

    schema = client.get("/openapi.json").json()
    assert "OAuth2PasswordBearer" in schema["components"]["securitySchemes"]
