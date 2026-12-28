import base64
import hashlib
import html
import importlib
import json
import os
import re
import secrets
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urljoin, urlparse

import httpx

from app.adapters.base import BoardAuthError

DEFAULT_TOKEN_PATH = Path(
    os.environ.get("SKYLIGHT_TOKEN_PATH", "/var/lib/opentick/skylight_token.json")
)

_REDIRECT_CODES = (301, 302, 303, 307, 308)
_CSRF_RE = re.compile(r'name="authenticity_token"[^>]*value="([^"]+)"')
_FORM_RE = re.compile(
    r"<form\b[^>]*action=\"([^\"]*)\"[^>]*>(.*?)</form>", re.IGNORECASE | re.DOTALL
)
_INPUT_RE = re.compile(r"<input\b([^>]*)/?>", re.IGNORECASE)
_ATTR_RE = re.compile(r'([a-zA-Z_:][a-zA-Z0-9_:\-]*)\s*=\s*"([^"]*)"')


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def save_credentials_file(
    token_path: Path,
    *,
    access_token: str,
    refresh_token: str | None,
    expires_at: float | None,
) -> None:
    """Atomically write Skylight OAuth2 credentials JSON with mode 0600."""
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


def _extract_form(body: str, page_url: str) -> tuple[str, dict[str, str], str]:
    """Extract (action_url, hidden_fields, code_field_name) from an MFA HTML page."""
    match = _FORM_RE.search(body)
    if match is None:
        raise BoardAuthError("Could not find Skylight MFA code form on challenge page")
    action_raw = html.unescape(match.group(1))
    form_html = match.group(2)
    action_url = urljoin(page_url, action_raw) if action_raw else page_url

    hidden: dict[str, str] = {}
    code_candidates: list[str] = []
    for inp in _INPUT_RE.finditer(form_html):
        attrs = {k.lower(): html.unescape(v) for k, v in _ATTR_RE.findall(inp.group(1))}
        name = attrs.get("name", "")
        if not name:
            continue
        inp_type = attrs.get("type", "text").lower()
        if inp_type == "hidden":
            hidden[name] = attrs.get("value", "")
        elif inp_type in {"text", "number", "tel", "password"}:
            code_candidates.append(name)

    preferred = next(
        (
            c
            for c in code_candidates
            if any(tok in c.lower() for tok in ("code", "otp", "token", "pin"))
        ),
        code_candidates[0] if code_candidates else "",
    )
    if not preferred:
        raise BoardAuthError("Could not identify MFA code input field on Skylight challenge page")
    return action_url, hidden, preferred


def _follow_redirects(
    client: httpx.Client,
    resp: httpx.Response,
    base_url: str,
    user_agent: str,
) -> httpx.Response:
    hops = 0
    while resp.status_code in _REDIRECT_CODES and resp.headers.get("location") and hops < 10:
        loc = resp.headers["location"]
        if loc.startswith("skylight-family:"):
            break
        target = loc if loc.startswith("http") else base_url + loc
        resp = client.get(target, headers={"User-Agent": user_agent}, follow_redirects=False)
        hops += 1
    return resp


def load_or_refresh_token_payload(
    token_path: Path,
    *,
    now: float | None = None,
    refresh_fn: Callable[[str], dict[str, Any]] | None = None,
    leeway_seconds: float = 60.0,
) -> dict[str, Any]:
    """Load credentials from ``token_path``, refreshing if expired."""
    if not token_path.exists():
        raise BoardAuthError(
            f"Skylight token file not found at {token_path}. Run 'opentick skylight-auth' first."
        )
    try:
        data = json.loads(token_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise BoardAuthError(f"Could not read Skylight token file: {exc}") from exc

    access_token = data.get("access_token")
    refresh_token = data.get("refresh_token")
    expires_at = data.get("expires_at")
    if not isinstance(access_token, str) or not access_token:
        raise BoardAuthError("Skylight token file is missing access_token")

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
        raise BoardAuthError("Skylight token expired and no refresh_token is available")

    if refresh_fn is None:
        pyskylight = importlib.import_module("pyskylight")
        try:
            creds = pyskylight.auth.refresh(refresh_token)
        except pyskylight.SkylightAuthError as exc:
            raise BoardAuthError(f"Skylight token refresh failed: {exc}") from exc
        refreshed = {
            "access_token": creds.access_token,
            "refresh_token": creds.refresh_token or refresh_token,
            "expires_at": creds.expires_at,
        }
    else:
        refreshed = refresh_fn(refresh_token)

    save_credentials_file(
        token_path,
        access_token=str(refreshed["access_token"]),
        refresh_token=str(refreshed["refresh_token"]) if refreshed.get("refresh_token") else None,
        expires_at=float(refreshed["expires_at"])
        if isinstance(refreshed.get("expires_at"), (int, float))
        else None,
    )
    return refreshed


def interactive_mfa_login(
    email: str,
    password: str,
    *,
    token_path: Path = DEFAULT_TOKEN_PATH,
    prompt_code: Callable[[str], str],
) -> Path:
    """Run Skylight OAuth2 PKCE login with email MFA code prompt and persist tokens."""
    constants = importlib.import_module("pyskylight.constants")
    base_url: str = constants.DEFAULT_BASE_URL.rstrip("/")
    ua: str = constants.BROWSER_UA
    client_id: str = constants.OAUTH_CLIENT_ID
    redirect_uri: str = constants.OAUTH_REDIRECT_URI
    scope: str = constants.OAUTH_SCOPE
    challenge_method: str = constants.OAUTH_CODE_CHALLENGE_METHOD

    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
    state = _b64url(secrets.token_bytes(18))

    with httpx.Client(timeout=30.0) as client:
        resp = client.get(
            base_url + "/oauth/authorize",
            params={
                "response_type": "code",
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "scope": scope,
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": challenge_method,
                "prompt": "login",
            },
            headers={"User-Agent": ua},
            follow_redirects=False,
        )
        resp = _follow_redirects(client, resp, base_url, ua)
        csrf_match = _CSRF_RE.search(resp.text)
        if csrf_match is None:
            raise BoardAuthError("Could not load Skylight login form (missing CSRF token)")

        resp = client.post(
            base_url + "/auth/session",
            data={"authenticity_token": csrf_match.group(1), "email": email, "password": password},
            headers={"User-Agent": ua},
            follow_redirects=False,
        )
        resp = _follow_redirects(client, resp, base_url, ua)

        location = resp.headers.get("location", "")
        if not location.startswith("skylight-family:"):
            # We landed on the email MFA challenge page
            action_url, hidden, code_field = _extract_form(resp.text, str(resp.url))
            code_value = prompt_code(
                "Enter the Skylight verification code sent to your email: "
            ).strip()
            if not code_value:
                raise BoardAuthError("MFA verification code cannot be empty")
            form_data = {**hidden, code_field: code_value}
            resp = client.post(
                action_url,
                data=form_data,
                headers={"User-Agent": ua},
                follow_redirects=False,
            )
            resp = _follow_redirects(client, resp, base_url, ua)
            location = resp.headers.get("location", "")

        if not location.startswith("skylight-family:"):
            raise BoardAuthError(
                f"Skylight login did not complete (HTTP {resp.status_code}, url={resp.url})"
            )

        query = parse_qs(urlparse(location).query)
        returned_state = query.get("state", [""])[0]
        if returned_state != state:
            raise BoardAuthError("Skylight OAuth state mismatch")
        auth_code = query.get("code", [""])[0]
        if not auth_code:
            raise BoardAuthError("Skylight OAuth authorization code missing")

        token_resp = client.post(
            base_url + "/oauth/token",
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "code": auth_code,
                "redirect_uri": redirect_uri,
                "code_verifier": verifier,
            },
            headers={"User-Agent": ua},
        )
        if token_resp.status_code >= 400:
            raise BoardAuthError(f"Skylight token exchange failed (HTTP {token_resp.status_code})")
        payload = token_resp.json()

    access_token = payload.get("access_token")
    if not isinstance(access_token, str) or not access_token:
        raise BoardAuthError("Skylight token response missing access_token")
    created = payload.get("created_at")
    expires_in = payload.get("expires_in")
    expires_at = (
        float(created) + float(expires_in)
        if isinstance(created, (int, float)) and isinstance(expires_in, (int, float))
        else None
    )
    refresh_token = payload.get("refresh_token")
    save_credentials_file(
        token_path,
        access_token=access_token,
        refresh_token=str(refresh_token) if refresh_token else None,
        expires_at=expires_at,
    )
    return token_path
