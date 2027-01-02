import base64
import hashlib
import json
import os
import secrets
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

from app.adapters.base import BoardAuthError

DEFAULT_MS_TODO_TOKEN_PATH = Path(
    os.environ.get("MS_TODO_TOKEN_PATH", "/var/lib/opentick/ms_todo_token.json")
)
MS_TODO_SCOPE = "Tasks.ReadWrite offline_access User.Read"


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _auth_url(tenant: str) -> str:
    return f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize"


def _token_url(tenant: str) -> str:
    return f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"


def save_ms_todo_tokens(
    token_path: Path,
    *,
    access_token: str,
    refresh_token: str | None,
    expires_at: float | None,
) -> None:
    """Atomically write Microsoft OAuth2 tokens JSON with mode 0600."""
    token_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = token_path.with_suffix(".tmp")
    payload = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expires_at": expires_at,
    }
    tmp_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, token_path)


def build_ms_todo_auth_url(
    client_id: str,
    *,
    tenant: str = "common",
    redirect_uri: str,
    state: str,
    code_challenge: str,
) -> str:
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": MS_TODO_SCOPE,
        "response_mode": "query",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{_auth_url(tenant)}?{urlencode(params)}"


def _extract_code(value: str, *, expected_state: str | None = None) -> str:
    text = value.strip()
    if not text:
        raise BoardAuthError("Authorization code cannot be empty")
    if text.startswith(("http://", "https://")):
        query = parse_qs(urlparse(text).query)
        if expected_state is not None:
            returned_state = query.get("state", [""])[0]
            if returned_state != expected_state:
                raise BoardAuthError("Microsoft OAuth state mismatch")
        code = query.get("code", [""])[0]
        if not code:
            raise BoardAuthError("Redirect URL does not contain an authorization code")
        return code
    return text


def load_or_refresh_ms_todo_tokens(
    token_path: Path,
    *,
    client_id: str,
    client_secret: str = "",
    tenant: str = "common",
    now: float | None = None,
    refresh_fn: Callable[[str], dict[str, Any]] | None = None,
    leeway_seconds: float = 60.0,
) -> dict[str, Any]:
    """Load Microsoft To Do tokens from ``token_path``, refreshing if expired."""
    if not token_path.exists():
        raise BoardAuthError(
            f"Microsoft To Do token file not found at {token_path}. "
            "Run 'opentick ms-todo-auth' first."
        )
    try:
        data = json.loads(token_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BoardAuthError(f"Could not read Microsoft To Do token file: {exc}") from exc

    access_token = data.get("access_token")
    refresh_token = data.get("refresh_token")
    expires_at = data.get("expires_at")
    if not isinstance(access_token, str) or not access_token:
        raise BoardAuthError("Microsoft To Do token file is missing access_token")

    current_time = now if now is not None else time.time()
    is_expired = isinstance(expires_at, (int, float)) and current_time >= (
        float(expires_at) - leeway_seconds
    )
    if not is_expired:
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "expires_at": expires_at,
        }

    if not isinstance(refresh_token, str) or not refresh_token:
        raise BoardAuthError("Microsoft To Do token expired and no refresh_token is available")

    if refresh_fn is None:
        form: dict[str, str] = {
            "client_id": client_id,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
            "scope": MS_TODO_SCOPE,
        }
        if client_secret:
            form["client_secret"] = client_secret
        with httpx.Client(timeout=30.0) as client:
            resp = client.post(_token_url(tenant), data=form)
        if resp.status_code >= 400:
            raise BoardAuthError(f"Microsoft token refresh failed (HTTP {resp.status_code})")
        body = resp.json()
        new_expires = (
            current_time + float(body["expires_in"])
            if isinstance(body.get("expires_in"), (int, float))
            else None
        )
        refreshed = {
            "access_token": body["access_token"],
            "refresh_token": body.get("refresh_token") or refresh_token,
            "expires_at": new_expires,
        }
    else:
        refreshed = refresh_fn(refresh_token)

    raw_expires = refreshed.get("expires_at")
    save_ms_todo_tokens(
        token_path,
        access_token=str(refreshed["access_token"]),
        refresh_token=str(refreshed["refresh_token"]) if refreshed.get("refresh_token") else None,
        expires_at=float(raw_expires) if isinstance(raw_expires, (int, float)) else None,
    )
    return refreshed


def interactive_ms_todo_auth(
    client_id: str,
    *,
    client_secret: str = "",
    tenant: str = "common",
    token_path: Path = DEFAULT_MS_TODO_TOKEN_PATH,
    redirect_uri: str = "http://127.0.0.1:8765/callback",
    show_message: Callable[[str], None] = print,
    prompt_input: Callable[[str], str] = input,
) -> Path:
    """Run headless-friendly PKCE OAuth2 flow for Microsoft To Do (Graph API)."""
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    state = _b64url(secrets.token_bytes(18))

    url = build_ms_todo_auth_url(
        client_id,
        tenant=tenant,
        redirect_uri=redirect_uri,
        state=state,
        code_challenge=challenge,
    )
    show_message("\nOpen this URL in your browser to authorize Microsoft To Do:\n")
    show_message(url)
    show_message(
        "\nAfter approving, the browser will redirect to localhost (which may fail to load)."
    )
    pasted = prompt_input("Paste the full redirected URL here: ")
    code = _extract_code(pasted, expected_state=state)

    form: dict[str, str] = {
        "client_id": client_id,
        "code": code,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": verifier,
        "scope": MS_TODO_SCOPE,
    }
    if client_secret:
        form["client_secret"] = client_secret

    with httpx.Client(timeout=30.0) as client:
        resp = client.post(_token_url(tenant), data=form)
    if resp.status_code >= 400:
        raise BoardAuthError(
            f"Microsoft token exchange failed (HTTP {resp.status_code}): {resp.text}"
        )
    body = resp.json()
    access_token = body.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise BoardAuthError("Microsoft token response missing access_token")
    expires_at = (
        time.time() + float(body["expires_in"])
        if isinstance(body.get("expires_in"), (int, float))
        else None
    )
    refresh_token = body.get("refresh_token")
    save_ms_todo_tokens(
        token_path,
        access_token=access_token,
        refresh_token=str(refresh_token) if refresh_token else None,
        expires_at=expires_at,
    )
    return token_path
