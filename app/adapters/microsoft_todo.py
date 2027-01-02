import datetime as dt
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from app.adapters.base import BoardAuthError, RemoteTask
from app.adapters.ms_todo_auth import DEFAULT_MS_TODO_TOKEN_PATH, load_or_refresh_ms_todo_tokens

MS_GRAPH_BASE = "https://graph.microsoft.com/v1.0"


def _parse_iso_dt(value: Any) -> dt.datetime | None:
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


def _parse_graph_due(obj: Any) -> tuple[dt.date | None, dt.time | None]:
    if not isinstance(obj, dict):
        return None, None
    raw = obj.get("dateTime")
    if not isinstance(raw, str) or not raw.strip():
        return None, None
    parsed = _parse_iso_dt(raw)
    if parsed is None:
        return None, None
    due_time = (
        parsed.time().replace(second=0, microsecond=0)
        if (parsed.hour != 0 or parsed.minute != 0)
        else None
    )
    return parsed.date(), due_time


def _task_to_remote(item: dict[str, Any]) -> RemoteTask | None:
    remote_id = str(item.get("id") or "").strip()
    if not remote_id:
        return None
    if "@removed" in item:
        return RemoteTask(remote_id=remote_id, title="", deleted=True)

    title = str(item.get("title") or "").strip()
    body_obj = item.get("body")
    notes = str(body_obj.get("content") or "") if isinstance(body_obj, dict) else ""
    status = str(item.get("status") or "").strip()
    due_date, due_time = _parse_graph_due(item.get("dueDateTime"))
    if due_date is None and item.get("reminderDateTime"):
        due_date, due_time = _parse_graph_due(item.get("reminderDateTime"))
    updated_at = _parse_iso_dt(item.get("lastModifiedDateTime"))
    return RemoteTask(
        remote_id=remote_id,
        title=title or "(Untitled)",
        notes=notes,
        due_date=due_date,
        due_time=due_time,
        completed=status == "completed",
        deleted=False,
        updated_at=updated_at,
    )


def _payload_to_graph_body(payload: dict[str, Any]) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": str(payload.get("title") or "").strip() or "(Untitled)",
        "body": {
            "contentType": "text",
            "content": str(payload.get("notes") or ""),
        },
        "status": "completed" if payload.get("status") == "done" else "notStarted",
        "importance": "high" if payload.get("importance") else "normal",
    }
    due_date = payload.get("due_date")
    due_time = payload.get("due_time")
    if isinstance(due_date, str) and len(due_date.strip()) >= 10:
        time_part = (
            f"{due_time.strip()[:5]}:00.0000000"
            if isinstance(due_time, str) and len(due_time.strip()) >= 5
            else "00:00:00.0000000"
        )
        body["dueDateTime"] = {
            "dateTime": f"{due_date.strip()[:10]}T{time_part}",
            "timeZone": "UTC",
        }
        if isinstance(due_time, str) and len(due_time.strip()) >= 5:
            body["isReminderOn"] = True
            body["reminderDateTime"] = {
                "dateTime": f"{due_date.strip()[:10]}T{time_part}",
                "timeZone": "UTC",
            }
    else:
        body["dueDateTime"] = None
    return body


class MicrosoftToDoAdapter:
    """Two-way adapter for Microsoft Graph To Do API v1 (bridges Samsung Reminders)."""

    def __init__(
        self,
        *,
        secret_ref: str = "",
        config_json: dict[str, Any] | None = None,
        token_path: Path | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        tenant: str | None = None,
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
            else DEFAULT_MS_TODO_TOKEN_PATH
        )
        self.client_id = (
            client_id if client_id is not None else os.environ.get("MS_TODO_CLIENT_ID", "")
        )
        self.client_secret = (
            client_secret
            if client_secret is not None
            else os.environ.get("MS_TODO_CLIENT_SECRET", "")
        )
        self.tenant = (
            tenant if tenant is not None else os.environ.get("MS_TODO_TENANT", "common")
        ) or "common"
        self.remote_list_id = str(self.config_json.get("remote_list_id") or "").strip()
        raw_delta = self.config_json.get("delta_link")
        self.last_delta_link: str | None = (
            raw_delta.strip() if isinstance(raw_delta, str) and raw_delta.strip() else None
        )
        self._token_loader = token_loader
        self._transport = transport
        self._timeout = timeout

    def _access_token(self) -> str:
        if self._token_loader is not None:
            return self._token_loader()
        tokens = load_or_refresh_ms_todo_tokens(
            self.token_path,
            client_id=self.client_id,
            client_secret=self.client_secret,
            tenant=self.tenant,
        )
        return str(tokens["access_token"])

    def _request_url(
        self,
        method: str,
        url: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        token = self._access_token()
        headers = {"Authorization": f"Bearer {token}"}
        with httpx.Client(transport=self._transport, timeout=self._timeout) as client:
            resp = client.request(method, url, headers=headers, json=json_body)
        if resp.status_code in (401, 403):
            raise BoardAuthError(f"Microsoft To Do auth failed (HTTP {resp.status_code})")
        if resp.status_code == 204 or not resp.content:
            return {}
        if resp.status_code >= 400:
            raise RuntimeError(f"Microsoft Graph API error (HTTP {resp.status_code})")
        return dict(resp.json())

    def _require_list_id(self) -> str:
        if not self.remote_list_id:
            raise RuntimeError("Microsoft To Do remote_list_id is not configured")
        return self.remote_list_id

    def list_lists(self) -> list[dict[str, str]]:
        data = self._request_url("GET", f"{MS_GRAPH_BASE}/me/todo/lists")
        items = data.get("value") or []
        results: list[dict[str, str]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            list_id = str(item.get("id") or "").strip()
            title = str(item.get("displayName") or "").strip()
            if list_id:
                results.append({"id": list_id, "title": title or list_id})
        return results

    def pull_changes(self, *, updated_since: dt.datetime | None = None) -> list[RemoteTask]:
        _ = updated_since  # Graph delta queries track state via @odata.deltaLink.
        list_id = self._require_list_id()
        next_url: str | None = (
            self.last_delta_link or f"{MS_GRAPH_BASE}/me/todo/lists/{list_id}/tasks/delta"
        )
        results: list[RemoteTask] = []
        while next_url:
            data = self._request_url("GET", next_url)
            for item in data.get("value") or []:
                if not isinstance(item, dict):
                    continue
                parsed = _task_to_remote(item)
                if parsed is not None:
                    results.append(parsed)
            delta_link = data.get("@odata.deltaLink")
            if isinstance(delta_link, str) and delta_link.strip():
                self.last_delta_link = delta_link.strip()
            raw_next = data.get("@odata.nextLink")
            next_url = raw_next.strip() if isinstance(raw_next, str) and raw_next.strip() else None
        return results

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        list_id = self._require_list_id()
        body = _payload_to_graph_body(payload)
        if remote_id:
            data = self._request_url(
                "PATCH",
                f"{MS_GRAPH_BASE}/me/todo/lists/{list_id}/tasks/{remote_id}",
                json_body=body,
            )
            return str(data.get("id") or remote_id)
        data = self._request_url(
            "POST",
            f"{MS_GRAPH_BASE}/me/todo/lists/{list_id}/tasks",
            json_body=body,
        )
        new_id = str(data.get("id") or "").strip()
        if not new_id:
            raise RuntimeError("Microsoft To Do create response missing task id")
        return new_id

    def complete(self, remote_id: str) -> None:
        list_id = self._require_list_id()
        self._request_url(
            "PATCH",
            f"{MS_GRAPH_BASE}/me/todo/lists/{list_id}/tasks/{remote_id}",
            json_body={"status": "completed"},
        )

    def delete(self, remote_id: str) -> None:
        list_id = self._require_list_id()
        self._request_url(
            "DELETE",
            f"{MS_GRAPH_BASE}/me/todo/lists/{list_id}/tasks/{remote_id}",
        )
