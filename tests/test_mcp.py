import base64
import hashlib
import json
import urllib.parse

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Household, HouseholdMember, SessionToken, Task, TaskList, User
from app.security import hash_password, hash_token


def _pkce_pair(verifier: str) -> tuple[str, str]:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _seed_user(
    db: Session,
    *,
    email: str = "mike@example.com",
    password: str = "secret123",
) -> User:
    household = Household(name="Home", timezone="Europe/London")
    user = User(
        email=email,
        display_name="Mike",
        password_hash=hash_password(password),
        is_active=True,
    )
    db.add_all([household, user])
    db.flush()
    db.add(HouseholdMember(household_id=household.id, user_id=user.id, role="owner"))
    db.add(
        TaskList(
            household_id=household.id,
            owner_id=user.id,
            name="Inbox",
            visibility="household",
        )
    )
    db.commit()
    return user


def _configure_oauth(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENTICK_PUBLIC_URL", "https://opentick.jarv.dev")
    monkeypatch.setenv("OPENTICK_OAUTH_CLIENT_ID", "gemini-client")
    monkeypatch.setenv("OPENTICK_OAUTH_CLIENT_SECRET", "super-secret-value")
    get_settings.cache_clear()


def test_oauth_metadata_and_unconfigured_503(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENTICK_PUBLIC_URL", "https://opentick.jarv.dev")
    monkeypatch.delenv("OPENTICK_OAUTH_CLIENT_ID", raising=False)
    monkeypatch.delenv("OPENTICK_OAUTH_CLIENT_SECRET", raising=False)
    get_settings.cache_clear()

    res_meta = client.get("/.well-known/oauth-protected-resource")
    assert res_meta.status_code == 200
    assert res_meta.json()["resource"] == "https://opentick.jarv.dev/mcp"

    as_meta = client.get("/.well-known/oauth-authorization-server")
    assert as_meta.status_code == 200
    body = as_meta.json()
    assert body["authorization_endpoint"] == "https://opentick.jarv.dev/oauth/authorize"
    assert body["token_endpoint"] == "https://opentick.jarv.dev/oauth/token"

    unconfigured = client.get(
        "/oauth/authorize",
        params={
            "response_type": "code",
            "client_id": "gemini-client",
            "redirect_uri": "https://oauth-redirect.googleusercontent.com/r/opentick",
        },
    )
    assert unconfigured.status_code == 503
    get_settings.cache_clear()


def test_oauth_pkce_flow_and_mcp_tool_execution(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _configure_oauth(monkeypatch)
    _seed_user(db_session)
    redirect_uri = "https://oauth-redirect.googleusercontent.com/r/opentick"
    verifier, challenge = _pkce_pair("test-pkce-verifier-1234567890")

    # Unauthenticated MCP request advertises RFC 9728 metadata
    unauth = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert unauth.status_code == 401
    assert "resource_metadata=" in unauth.headers["www-authenticate"]
    assert client.get("/mcp").status_code == 405

    # Authorize form renders cleanly
    form_page = client.get(
        "/oauth/authorize",
        params={
            "response_type": "code",
            "client_id": "gemini-client",
            "redirect_uri": redirect_uri,
            "state": "xyz-state",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        },
    )
    assert form_page.status_code == 200
    assert "Connect OpenTick" in form_page.text

    # Wrong password rejected
    bad_login = client.post(
        "/oauth/authorize",
        data={
            "response_type": "code",
            "client_id": "gemini-client",
            "redirect_uri": redirect_uri,
            "state": "xyz-state",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "email": "mike@example.com",
            "password": "wrong",
        },
        follow_redirects=False,
    )
    assert bad_login.status_code == 401

    # Valid login issues redirect with single-use code
    good_login = client.post(
        "/oauth/authorize",
        data={
            "response_type": "code",
            "client_id": "gemini-client",
            "redirect_uri": redirect_uri,
            "state": "xyz-state",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "email": "mike@example.com",
            "password": "secret123",
        },
        follow_redirects=False,
    )
    assert good_login.status_code == 302
    parsed = urllib.parse.urlparse(good_login.headers["location"])
    qs = dict(urllib.parse.parse_qsl(parsed.query))
    assert qs["state"] == "xyz-state"
    code = qs["code"]

    # Wrong client secret fails
    bad_secret = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": "gemini-client",
            "client_secret": "nope",
            "code_verifier": verifier,
        },
    )
    assert bad_secret.status_code == 401

    # Re-authorize for a fresh code, then test wrong PKCE verifier consumes it
    good_login2 = client.post(
        "/oauth/authorize",
        data={
            "response_type": "code",
            "client_id": "gemini-client",
            "redirect_uri": redirect_uri,
            "state": "s2",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "email": "mike@example.com",
            "password": "secret123",
        },
        follow_redirects=False,
    )
    parsed2 = urllib.parse.urlparse(good_login2.headers["location"])
    code2 = dict(urllib.parse.parse_qsl(parsed2.query))["code"]
    bad_pkce = client.post(
        "/oauth/token",
        data={
            "grant_type": "authorization_code",
            "code": code2,
            "redirect_uri": redirect_uri,
            "client_id": "gemini-client",
            "client_secret": "super-secret-value",
            "code_verifier": "wrong-verifier",
        },
    )
    assert bad_pkce.status_code == 400

    # Valid code exchange via HTTP Basic auth succeeds
    good_login3 = client.post(
        "/oauth/authorize",
        data={
            "response_type": "code",
            "client_id": "gemini-client",
            "redirect_uri": redirect_uri,
            "state": "s3",
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "email": "mike@example.com",
            "password": "secret123",
        },
        follow_redirects=False,
    )
    parsed3 = urllib.parse.urlparse(good_login3.headers["location"])
    code3 = dict(urllib.parse.parse_qsl(parsed3.query))["code"]
    basic = base64.b64encode(b"gemini-client:super-secret-value").decode("ascii")
    tok_res = client.post(
        "/oauth/token",
        headers={"Authorization": f"Basic {basic}"},
        data={
            "grant_type": "authorization_code",
            "code": code3,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
        },
    )
    assert tok_res.status_code == 200
    access_token = tok_res.json()["access_token"]
    assert tok_res.json()["token_type"] == "Bearer"

    # Stored SHA-256 hashed in sessions
    stored = db_session.execute(
        select(SessionToken).where(SessionToken.token_hash == hash_token(access_token))
    ).scalar_one_or_none()
    assert stored is not None

    # Single-use code cannot be replayed
    replay = client.post(
        "/oauth/token",
        headers={"Authorization": f"Basic {basic}"},
        data={
            "grant_type": "authorization_code",
            "code": code3,
            "redirect_uri": redirect_uri,
            "code_verifier": verifier,
        },
    )
    assert replay.status_code == 400

    headers = {"Authorization": f"Bearer {access_token}"}

    # MCP initialize
    init = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26"},
        },
    )
    assert init.status_code == 200
    assert init.json()["result"]["serverInfo"]["name"] == "opentick"

    # Notification returns 202
    notif = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    assert notif.status_code == 202

    # tools/list exposes OpenTick tools
    tools_res = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    assert tools_res.status_code == 200
    tool_names = {t["name"] for t in tools_res.json()["result"]["tools"]}
    assert "create_task" in tool_names
    assert "list_today_tasks" in tool_names

    # tools/call creates a task in OpenTick
    call_res = client.post(
        "/mcp",
        headers=headers,
        json={
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "create_task",
                "arguments": {"title": "Buy milk via Gemini"},
            },
        },
    )
    assert call_res.status_code == 200
    payload = call_res.json()["result"]
    assert payload["isError"] is False
    parsed_text = json.loads(payload["content"][0]["text"])
    assert parsed_text["ok"] is True

    created_task = db_session.execute(
        select(Task).where(Task.title == "Buy milk via Gemini")
    ).scalar_one_or_none()
    assert created_task is not None

    # Unknown method returns -32601
    unknown = client.post(
        "/mcp",
        headers=headers,
        json={"jsonrpc": "2.0", "id": 4, "method": "does/notExist"},
    )
    assert unknown.status_code == 200
    assert unknown.json()["error"]["code"] == -32601

    get_settings.cache_clear()
