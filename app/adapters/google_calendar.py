import datetime as dt
import os
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from app.adapters.base import BoardAuthError
from app.adapters.gcal_auth import DEFAULT_GCAL_TOKEN_PATH, load_or_refresh_gcal_tokens

GCAL_API_BASE = "https://www.googleapis.com/calendar/v3"


def _event_body_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    title = str(payload.get("title", "")).strip() or "OpenTick task"
    notes = str(payload.get("notes", "")).strip()
    raw_due = payload.get("due_date")
    if isinstance(raw_due, str) and raw_due:
        start_date = dt.date.fromisoformat(raw_due)
    else:
        start_date = dt.datetime.now(dt.UTC).date()
    end_date = start_date + dt.timedelta(days=1)

    body: dict[str, Any] = {
        "summary": title,
        "start": {"date": start_date.isoformat()},
        "end": {"date": end_date.isoformat()},
    }
    if notes:
        body["description"] = notes
    if payload.get("id") is not None:
        body["extendedProperties"] = {"private": {"opentick_task_id": str(payload["id"])}}
    return body


class GoogleCalendarAdapter:
    """Lightweight httpx adapter for Google Calendar two-way event sync."""

    def __init__(
        self,
        *,
        secret_ref: str = "GCAL_CLIENT_ID",
        config_json: dict[str, Any] | None = None,
        token_path: Path = DEFAULT_GCAL_TOKEN_PATH,
        http_client: httpx.Client | None = None,
    ) -> None:
        self.secret_ref = secret_ref
        self.config_json = config_json or {}
        self.calendar_id = str(self.config_json.get("calendar_id", "primary")).strip() or "primary"
        self.token_path = token_path
        self._http_client = http_client

    def _get_client_creds(self) -> tuple[str, str]:
        client_id = os.environ.get(self.secret_ref, "") or os.environ.get("GCAL_CLIENT_ID", "")
        client_secret = os.environ.get("GCAL_CLIENT_SECRET", "")
        if not client_id or not client_secret:
            raise BoardAuthError("GCAL_CLIENT_ID and GCAL_CLIENT_SECRET must be set")
        return client_id, client_secret

    def _auth_headers(self) -> dict[str, str]:
        client_id, client_secret = self._get_client_creds()
        tokens = load_or_refresh_gcal_tokens(
            self.token_path,
            client_id=client_id,
            client_secret=client_secret,
        )
        return {"Authorization": f"Bearer {tokens['access_token']}"}

    def _request(
        self,
        method: str,
        path: str,
        *,
        json_body: dict[str, Any] | None = None,
    ) -> httpx.Response:
        headers = self._auth_headers()
        url = f"{GCAL_API_BASE}{path}"
        if self._http_client is not None:
            resp = self._http_client.request(method, url, headers=headers, json=json_body)
        else:
            with httpx.Client(timeout=30.0) as client:
                resp = client.request(method, url, headers=headers, json=json_body)
        if resp.status_code in {401, 403}:
            raise BoardAuthError(f"Google Calendar auth rejected (HTTP {resp.status_code})")
        return resp

    def list_calendars(self) -> list[dict[str, Any]]:
        """List all Google Calendars accessible by the authorized account."""
        headers = self._auth_headers()
        url = f"{GCAL_API_BASE}/users/me/calendarList"
        params = {"maxResults": "250"}
        if self._http_client is not None:
            resp = self._http_client.get(url, headers=headers, params=params)
        else:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url, headers=headers, params=params)
        if resp.status_code in {401, 403}:
            raise BoardAuthError(f"Google Calendar auth rejected (HTTP {resp.status_code})")
        resp.raise_for_status()
        items = resp.json().get("items", [])
        calendars: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            cal_id = str(item.get("id", "")).strip()
            if not cal_id:
                continue
            calendars.append(
                {
                    "id": cal_id,
                    "summary": str(item.get("summaryOverride") or item.get("summary") or cal_id),
                    "background_color": str(item.get("backgroundColor") or ""),
                    "primary": bool(item.get("primary", False)),
                }
            )
        calendars.sort(key=lambda c: (not c["primary"], c["summary"].lower()))
        return calendars

    def list_events(
        self,
        *,
        after: str,
        before: str,
        calendar_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """List events from Google Calendar within ``[after, before]`` (YYYY-MM-DD)."""
        target_id = (calendar_id or self.calendar_id).strip() or "primary"
        encoded_id = quote(target_id, safe="")
        headers = self._auth_headers()
        url = f"{GCAL_API_BASE}/calendars/{encoded_id}/events"
        params = {
            "singleEvents": "true",
            "orderBy": "startTime",
            "timeMin": f"{after}T00:00:00Z",
            "timeMax": f"{before}T23:59:59Z",
            "maxResults": "250",
        }
        if self._http_client is not None:
            resp = self._http_client.get(url, headers=headers, params=params)
        else:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url, headers=headers, params=params)
        if resp.status_code in {401, 403}:
            raise BoardAuthError(f"Google Calendar auth rejected (HTTP {resp.status_code})")
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        items = resp.json().get("items", [])
        events: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict) or item.get("status") == "cancelled":
                continue
            raw_start = item.get("start")
            start_obj = raw_start if isinstance(raw_start, dict) else {}
            raw_end = item.get("end")
            end_obj = raw_end if isinstance(raw_end, dict) else {}
            all_day = "date" in start_obj
            start_val = str(start_obj.get("date") or start_obj.get("dateTime") or "")
            end_val = str(end_obj.get("date") or end_obj.get("dateTime") or "")
            if not start_val:
                continue
            events.append(
                {
                    "id": str(item.get("id", "")),
                    "summary": str(item.get("summary") or "(Untitled event)"),
                    "description": str(item.get("description") or ""),
                    "location": str(item.get("location") or ""),
                    "start": start_val,
                    "end": end_val,
                    "all_day": all_day,
                    "html_link": str(item.get("htmlLink") or ""),
                    "calendar_id": target_id,
                }
            )
        return events

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        body = _event_body_from_payload(payload)
        if remote_id is None:
            resp = self._request(
                "POST",
                f"/calendars/{self.calendar_id}/events",
                json_body=body,
            )
            resp.raise_for_status()
            event_id = resp.json().get("id")
            if not isinstance(event_id, str) or not event_id:
                raise ValueError("Google Calendar response missing event id")
            return event_id

        resp = self._request(
            "PATCH",
            f"/calendars/{self.calendar_id}/events/{remote_id}",
            json_body=body,
        )
        resp.raise_for_status()
        return remote_id

    def complete(self, remote_id: str) -> None:
        resp = self._request(
            "PATCH",
            f"/calendars/{self.calendar_id}/events/{remote_id}",
            json_body={
                "colorId": "2",
                "extendedProperties": {"private": {"opentick_status": "done"}},
            },
        )
        resp.raise_for_status()

    def delete(self, remote_id: str) -> None:
        resp = self._request(
            "DELETE",
            f"/calendars/{self.calendar_id}/events/{remote_id}",
        )
        if resp.status_code in {404, 410}:
            return
        resp.raise_for_status()
