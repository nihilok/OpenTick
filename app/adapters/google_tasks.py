import datetime as dt
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from app.adapters.base import BoardAuthError, RemoteTask
from app.adapters.gcal_auth import DEFAULT_GCAL_TOKEN_PATH, load_or_refresh_gcal_tokens

GTASKS_API_BASE = "https://tasks.googleapis.com/tasks/v1"


def _parse_rfc3339(value: Any) -> dt.datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=dt.UTC)
    return parsed.astimezone(dt.UTC)


def _parse_due_date(value: Any) -> dt.date | None:
    if not isinstance(value, str) or not value.strip():
        return None
    raw = value.strip()[:10]
    try:
        return dt.date.fromisoformat(raw)
    except ValueError:
        return None


def _format_rfc3339(value: dt.datetime) -> str:
    utc = value.replace(tzinfo=dt.UTC) if value.tzinfo is None else value.astimezone(dt.UTC)
    return utc.isoformat().replace("+00:00", "Z")


def _task_to_remote(item: dict[str, Any]) -> RemoteTask | None:
    remote_id = str(item.get("id") or "").strip()
    if not remote_id:
        return None
    title = str(item.get("title") or "").strip()
    notes = str(item.get("notes") or "")
    status = str(item.get("status") or "").strip()
    deleted = bool(item.get("deleted", False))
    due_date = _parse_due_date(item.get("due"))
    updated_at = _parse_rfc3339(item.get("updated"))
    return RemoteTask(
        remote_id=remote_id,
        title=title or "(Untitled)",
        notes=notes,
        due_date=due_date,
        due_time=None,  # Google Tasks API omits time-of-day on `due`.
        completed=status == "completed",
        deleted=deleted,
        updated_at=updated_at,
    )


def _payload_to_gtask_body(payload: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": str(payload.get("title") or "").strip() or "(Untitled)",
        "notes": str(payload.get("notes") or ""),
        "status": "completed" if payload.get("status") == "done" else "needsAction",
    }
    due_date = payload.get("due_date")
    if isinstance(due_date, str) and len(due_date.strip()) >= 10:
        body["due"] = f"{due_date.strip()[:10]}T00:00:00.000Z"
    else:
        body["due"] = None
    return body


class GoogleTasksAdapter:
    """Two-way adapter for Google Tasks REST API v1."""

    def __init__(
        self,
        *,
        secret_ref: str = "",
        config_json: dict[str, Any] | None = None,
        token_path: Path | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        token_loader: Callable[[], str] | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 20.0,
    ) -> None:
        self.secret_ref = secret_ref
        self.config_json = config_json or {}
        configured_path = self.config_json.get("token_path")
        self.token_path = (
            token_path
            if token_path is not None
            else Path(str(configured_path))
            if configured_path
            else DEFAULT_GCAL_TOKEN_PATH
        )
        self.client_id = (
            client_id if client_id is not None else os.environ.get("GCAL_CLIENT_ID", "")
        )
        self.client_secret = (
            client_secret if client_secret is not None else os.environ.get("GCAL_CLIENT_SECRET", "")
        )
        self.remote_list_id = str(self.config_json.get("remote_list_id") or "@default").strip()
        self._token_loader = token_loader
        self._transport = transport
        self._timeout = timeout

    def _access_token(self) -> str:
        if self._token_loader is not None:
            return self._token_loader()
        tokens = load_or_refresh_gcal_tokens(
            self.token_path,
            client_id=self.client_id,
            client_secret=self.client_secret,
        )
        return str(tokens["access_token"])

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        token = self._access_token()
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            resp = client.request(
                method,
                f"{GTASKS_API_BASE}{path}",
                headers=headers,
                params=params,
                json=json_body,
            )
        if resp.status_code in (401, 403):
            raise BoardAuthError(f"Google Tasks auth failed (HTTP {resp.status_code})")
        if resp.status_code == 204 or not resp.content:
            return {}
        if resp.status_code >= 400:
            raise RuntimeError(f"Google Tasks API error (HTTP {resp.status_code})")
        return dict(resp.json())

    def list_lists(self) -> list[dict[str, str]]:
        data = self._request("GET", "/users/@me/lists", params={"maxResults": 100})
        items = data.get("items") or []
        results: list[dict[str, str]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            list_id = str(item.get("id") or "").strip()
            title = str(item.get("title") or "").strip()
            if list_id:
                results.append({"id": list_id, "title": title or list_id})
        return results

    def pull_changes(self, *, updated_since: dt.datetime | None = None) -> list[RemoteTask]:
        params: dict[str, Any] = {
            "showCompleted": "true",
            "showHidden": "true",
            "showDeleted": "true",
            "maxResults": 100,
        }
        if updated_since is not None:
            params["updatedMin"] = _format_rfc3339(updated_since)

        results: list[RemoteTask] = []
        page_token: str | None = None
        while True:
            if page_token:
                params["pageToken"] = page_token
            data = self._request("GET", f"/lists/{self.remote_list_id}/tasks", params=params)
            for item in data.get("items") or []:
                if not isinstance(item, dict):
                    continue
                parsed = _task_to_remote(item)
                if parsed is not None:
                    results.append(parsed)
            next_token = data.get("nextPageToken")
            if isinstance(next_token, str) and next_token:
                page_token = next_token
            else:
                break
        return results

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        body = _payload_to_gtask_body(payload)
        if remote_id:
            data = self._request(
                "PATCH",
                f"/lists/{self.remote_list_id}/tasks/{remote_id}",
                json_body=body,
            )
            return str(data.get("id") or remote_id)
        data = self._request(
            "POST",
            f"/lists/{self.remote_list_id}/tasks",
            json_body=body,
        )
        new_id = str(data.get("id") or "").strip()
        if not new_id:
            raise RuntimeError("Google Tasks create response missing task id")
        return new_id

    def complete(self, remote_id: str) -> None:
        self._request(
            "PATCH",
            f"/lists/{self.remote_list_id}/tasks/{remote_id}",
            json_body={"status": "completed"},
        )

    def delete(self, remote_id: str) -> None:
        self._request("DELETE", f"/lists/{self.remote_list_id}/tasks/{remote_id}")
