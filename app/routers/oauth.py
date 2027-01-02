import base64
import datetime as dt
import hashlib
import html
import secrets
import threading
import urllib.parse
import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.models import HouseholdMember, SessionToken, User
from app.security import generate_opaque_token, hash_token, verify_password

router = APIRouter(tags=["oauth"])

_AUTH_CODE_TTL_SECONDS = 300


@dataclass(frozen=True, slots=True)
class _AuthCodeEntry:
    user_id: uuid.UUID
    household_id: uuid.UUID
    client_id: str
    redirect_uri: str
    code_challenge: str
    code_challenge_method: str
    expires_at: dt.datetime


_codes_lock = threading.Lock()
_auth_codes: dict[bytes, _AuthCodeEntry] = {}


def public_base_url(request: Request) -> str:
    """Resolve the canonical external origin for OAuth and MCP metadata URLs."""
    configured = get_settings().opentick_public_url.strip().rstrip("/")
    if configured:
        return configured
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",")[0].strip()
    forwarded_host = request.headers.get("x-forwarded-host", "").split(",")[0].strip()
    proto = forwarded_proto or request.url.scheme
    host = forwarded_host or request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}".rstrip("/")


def _oauth_credentials() -> tuple[str, str]:
    settings = get_settings()
    client_id = settings.opentick_oauth_client_id.strip()
    client_secret = settings.opentick_oauth_client_secret.strip()
    if not client_id or not client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OAuth connector is not configured on this server.",
        )
    return client_id, client_secret


def _is_allowed_redirect_uri(redirect_uri: str) -> bool:
    parsed = urllib.parse.urlparse(redirect_uri)
    if parsed.scheme == "https" and bool(parsed.netloc):
        return True
    return bool(parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1"))


def _cleanup_expired_codes(now: dt.datetime) -> None:
    expired = [k for k, v in _auth_codes.items() if v.expires_at <= now]
    for key in expired:
        _auth_codes.pop(key, None)


def _store_auth_code(entry: _AuthCodeEntry) -> str:
    raw_code = secrets.token_urlsafe(32)
    code_hash = hash_token(raw_code)
    now = dt.datetime.now(dt.UTC)
    with _codes_lock:
        _cleanup_expired_codes(now)
        _auth_codes[code_hash] = entry
    return raw_code


def _consume_auth_code(raw_code: str) -> _AuthCodeEntry | None:
    code_hash = hash_token(raw_code)
    now = dt.datetime.now(dt.UTC)
    with _codes_lock:
        _cleanup_expired_codes(now)
        return _auth_codes.pop(code_hash, None)


def _verify_pkce_s256(verifier: str, challenge: str) -> bool:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    computed = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return secrets.compare_digest(computed, challenge)


def _extract_client_creds(
    request: Request,
    form_client_id: str,
    form_client_secret: str,
) -> tuple[str, str]:
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("basic "):
        encoded = auth_header[6:].strip()
        try:
            decoded = base64.b64decode(encoded).decode("utf-8")
            basic_id, _, basic_secret = decoded.partition(":")
            return urllib.parse.unquote_plus(basic_id), urllib.parse.unquote_plus(basic_secret)
        except ValueError, UnicodeDecodeError:
            return "", ""
    return form_client_id, form_client_secret


def _render_authorize_page(
    *,
    client_id: str,
    redirect_uri: str,
    state: str,
    scope: str,
    code_challenge: str,
    code_challenge_method: str,
    error: str = "",
) -> str:
    error_html = f'<div class="error">{html.escape(error)}</div>' if error else ""
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Authorize OpenTick</title>
  <style>
    :root {{ color-scheme: dark; }}
    body {{
      margin: 0; min-height: 100vh; display: grid; place-items: center;
      font-family: system-ui, -apple-system, sans-serif;
      background: #0f1115; color: #f1f5f9; padding: 16px;
    }}
    .card {{
      width: 100%; max-width: 380px; background: #181b22;
      border: 1px solid #2b303c; border-radius: 14px; padding: 24px;
      box-sizing: border-box;
    }}
    h1 {{ margin: 0 0 8px; font-size: 1.25rem; }}
    p {{ margin: 0 0 18px; color: #94a3b8; font-size: 0.9rem; line-height: 1.45; }}
    label {{ display: block; font-size: 0.82rem; color: #cbd5e1; margin: 12px 0 4px; }}
    input {{
      width: 100%; box-sizing: border-box; padding: 10px 12px; font-size: 16px;
      border-radius: 8px; border: 1px solid #334155; background: #0f1115; color: #f8fafc;
    }}
    button {{
      width: 100%; margin-top: 18px; padding: 11px 14px; border: 0; border-radius: 8px;
      background: #3b82f6; color: white; font-size: 0.95rem; font-weight: 600; cursor: pointer;
    }}
    button:hover {{ background: #2563eb; }}
    .error {{
      background: #451a1a; border: 1px solid #7f1d1d; color: #fecaca;
      border-radius: 8px; padding: 10px 12px; font-size: 0.85rem; margin-bottom: 12px;
    }}
  </style>
</head>
<body>
  <main class="card">
    <h1>Connect OpenTick</h1>
    <p>Sign in to authorize <strong>{html.escape(client_id)}</strong> to read and create
       your OpenTick tasks, habits, and time entries.</p>
    {error_html}
    <form method="post" action="/oauth/authorize">
      <input type="hidden" name="response_type" value="code" />
      <input type="hidden" name="client_id" value="{html.escape(client_id)}" />
      <input type="hidden" name="redirect_uri" value="{html.escape(redirect_uri)}" />
      <input type="hidden" name="state" value="{html.escape(state)}" />
      <input type="hidden" name="scope" value="{html.escape(scope)}" />
      <input type="hidden" name="code_challenge" value="{html.escape(code_challenge)}" />
      <input type="hidden" name="code_challenge_method"
             value="{html.escape(code_challenge_method)}" />
      <label for="email">Email</label>
      <input id="email" name="email" type="email" autocomplete="username" required />
      <label for="password">Password</label>
      <input id="password" name="password" type="password"
             autocomplete="current-password" required />
      <button type="submit">Authorize</button>
    </form>
  </main>
</body>
</html>"""


@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/mcp")
def oauth_protected_resource(request: Request) -> JSONResponse:
    base = public_base_url(request)
    return JSONResponse(
        {
            "resource": f"{base}/mcp",
            "authorization_servers": [base],
            "bearer_methods_supported": ["header"],
            "scopes_supported": ["opentick"],
        }
    )


@router.get("/.well-known/oauth-authorization-server")
def oauth_authorization_server(request: Request) -> JSONResponse:
    base = public_base_url(request)
    return JSONResponse(
        {
            "issuer": base,
            "authorization_endpoint": f"{base}/oauth/authorize",
            "token_endpoint": f"{base}/oauth/token",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code"],
            "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"],
            "code_challenge_methods_supported": ["S256"],
            "scopes_supported": ["opentick"],
        }
    )


@router.get("/oauth/authorize", response_class=HTMLResponse)
def oauth_authorize_get(
    response_type: Annotated[str, Query()] = "",
    client_id: Annotated[str, Query()] = "",
    redirect_uri: Annotated[str, Query()] = "",
    state: Annotated[str, Query()] = "",
    scope: Annotated[str, Query()] = "opentick",
    code_challenge: Annotated[str, Query()] = "",
    code_challenge_method: Annotated[str, Query()] = "S256",
) -> HTMLResponse:
    expected_client_id, _ = _oauth_credentials()
    if response_type != "code":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported response_type"
        )
    if not secrets.compare_digest(client_id, expected_client_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid client_id")
    if not _is_allowed_redirect_uri(redirect_uri):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid redirect_uri")
    if code_challenge and code_challenge_method != "S256":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only S256 code_challenge_method is supported",
        )
    return HTMLResponse(
        _render_authorize_page(
            client_id=client_id,
            redirect_uri=redirect_uri,
            state=state,
            scope=scope,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
        )
    )


@router.post("/oauth/authorize")
def oauth_authorize_post(
    db: Annotated[Session, Depends(get_db)],
    response_type: Annotated[str, Form()] = "",
    client_id: Annotated[str, Form()] = "",
    redirect_uri: Annotated[str, Form()] = "",
    state: Annotated[str, Form()] = "",
    scope: Annotated[str, Form()] = "opentick",
    code_challenge: Annotated[str, Form()] = "",
    code_challenge_method: Annotated[str, Form()] = "S256",
    email: Annotated[str, Form()] = "",
    password: Annotated[str, Form()] = "",
) -> Response:
    expected_client_id, _ = _oauth_credentials()
    if response_type != "code":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported response_type"
        )
    if not secrets.compare_digest(client_id, expected_client_id):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid client_id")
    if not _is_allowed_redirect_uri(redirect_uri):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid redirect_uri")
    if code_challenge and code_challenge_method != "S256":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only S256 code_challenge_method is supported",
        )

    user = db.execute(select(User).where(User.email == email.strip().lower())).scalar_one_or_none()
    if (
        user is None
        or not user.is_active
        or user.password_hash is None
        or not verify_password(user.password_hash, password)
    ):
        return HTMLResponse(
            _render_authorize_page(
                client_id=client_id,
                redirect_uri=redirect_uri,
                state=state,
                scope=scope,
                code_challenge=code_challenge,
                code_challenge_method=code_challenge_method,
                error="Invalid email or password.",
            ),
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    membership = db.execute(
        select(HouseholdMember)
        .where(HouseholdMember.user_id == user.id)
        .order_by(HouseholdMember.joined_at.asc())
    ).scalar_one_or_none()
    if membership is None:
        return HTMLResponse(
            _render_authorize_page(
                client_id=client_id,
                redirect_uri=redirect_uri,
                state=state,
                scope=scope,
                code_challenge=code_challenge,
                code_challenge_method=code_challenge_method,
                error="This account does not belong to any household.",
            ),
            status_code=status.HTTP_403_FORBIDDEN,
        )

    code = _store_auth_code(
        _AuthCodeEntry(
            user_id=user.id,
            household_id=membership.household_id,
            client_id=expected_client_id,
            redirect_uri=redirect_uri,
            code_challenge=code_challenge,
            code_challenge_method=code_challenge_method,
            expires_at=dt.datetime.now(dt.UTC) + dt.timedelta(seconds=_AUTH_CODE_TTL_SECONDS),
        )
    )

    parsed = urllib.parse.urlparse(redirect_uri)
    params = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
    params["code"] = code
    if state:
        params["state"] = state
    location = urllib.parse.urlunparse(parsed._replace(query=urllib.parse.urlencode(params)))
    return RedirectResponse(url=location, status_code=status.HTTP_302_FOUND)


@router.post("/oauth/token")
def oauth_token(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    grant_type: Annotated[str, Form()] = "",
    code: Annotated[str, Form()] = "",
    redirect_uri: Annotated[str, Form()] = "",
    client_id: Annotated[str, Form()] = "",
    client_secret: Annotated[str, Form()] = "",
    code_verifier: Annotated[str, Form()] = "",
) -> JSONResponse:
    expected_client_id, expected_client_secret = _oauth_credentials()
    supplied_id, supplied_secret = _extract_client_creds(request, client_id, client_secret)
    if not secrets.compare_digest(supplied_id, expected_client_id) or not secrets.compare_digest(
        supplied_secret, expected_client_secret
    ):
        return JSONResponse(
            {"error": "invalid_client", "error_description": "Invalid client credentials"},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if grant_type != "authorization_code":
        return JSONResponse(
            {"error": "unsupported_grant_type", "error_description": "Use authorization_code"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    entry = _consume_auth_code(code) if code else None
    if entry is None:
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "Invalid or expired code"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if entry.client_id != expected_client_id or entry.redirect_uri != redirect_uri:
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "redirect_uri or client mismatch"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if entry.code_challenge and (
        not code_verifier or not _verify_pkce_s256(code_verifier, entry.code_challenge)
    ):
        return JSONResponse(
            {"error": "invalid_grant", "error_description": "Invalid PKCE code_verifier"},
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    settings = get_settings()
    ttl_seconds = settings.session_ttl_hours * 3600
    raw_token = generate_opaque_token()
    expires_at = dt.datetime.now(dt.UTC) + dt.timedelta(seconds=ttl_seconds)

    db.add(
        SessionToken(
            token_hash=hash_token(raw_token),
            user_id=entry.user_id,
            household_id=entry.household_id,
            expires_at=expires_at,
        )
    )
    db.commit()

    return JSONResponse(
        {
            "access_token": raw_token,
            "token_type": "Bearer",
            "expires_in": ttl_seconds,
            "scope": "opentick",
        },
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )
