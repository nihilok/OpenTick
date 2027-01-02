import importlib
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.adapters.base import BoardAdapter, BoardAuthError, NullBoardAdapter
from app.adapters.google_calendar import GoogleCalendarAdapter
from app.adapters.skylight_auth import DEFAULT_TOKEN_PATH, load_or_refresh_token_payload


def _parse_secret(secret: str) -> tuple[str, str]:
    email, sep, password = secret.partition(":")
    if not sep or not email.strip() or not password:
        raise BoardAuthError("Skylight secret must be formatted as 'email:password'")
    return email.strip(), password


def _extract_id(result: Any) -> str:
    if isinstance(result, dict):
        if "id" in result and result["id"] is not None:
            return str(result["id"])
        data = result.get("data")
        if isinstance(data, dict) and data.get("id") is not None:
            return str(data["id"])
    attr_id = getattr(result, "id", None)
    if attr_id is not None:
        return str(attr_id)
    raise ValueError(f"Could not extract Skylight chore id from response: {type(result).__name__}")


def _default_skylight_client_from_token(token_path: Path) -> Any:
    pyskylight = importlib.import_module("pyskylight")
    payload = load_or_refresh_token_payload(token_path)
    creds = pyskylight.Credentials(
        access_token=payload["access_token"],
        refresh_token=payload.get("refresh_token"),
        expires_at=payload.get("expires_at"),
    )
    return pyskylight.SkylightClient(creds)


def _default_skylight_login(email: str, password: str) -> Any:
    if DEFAULT_TOKEN_PATH.exists():
        return _default_skylight_client_from_token(DEFAULT_TOKEN_PATH)
    pyskylight = importlib.import_module("pyskylight")
    try:
        return pyskylight.SkylightClient.login(email, password)
    except pyskylight.SkylightAuthError as exc:
        raise BoardAuthError(
            "Skylight authentication failed (if MFA is enabled, "
            f"run 'opentick skylight-auth'): {exc}"
        ) from exc


class SkylightAdapter:
    """Adapter for Skylight Calendar chores via ``pyskylight``.

    Reads credentials strictly from the env var named by ``secret_ref``
    (formatted as ``email:password``). Run ``sync-worker`` with ``replicas: 1``
    for Skylight token file safety.
    """

    def __init__(
        self,
        *,
        secret_ref: str,
        config_json: dict[str, Any],
        client_factory: Callable[[str, str], Any] | None = None,
    ) -> None:
        self.secret_ref = secret_ref
        self.config_json = config_json
        self.frame_id = str(config_json.get("frame_id", "")).strip()
        self.default_category_id = str(config_json.get("default_category_id", "")).strip() or None
        self.user_category_map: dict[str, str] = {
            str(k): str(v) for k, v in dict(config_json.get("user_category_map", {})).items()
        }
        self._client_factory = client_factory or _default_skylight_login
        self._client: Any | None = None

    def _require_secret(self) -> tuple[str, str]:
        raw = os.environ.get(self.secret_ref, "")
        if not raw:
            raise BoardAuthError(f"Missing secret for ref '{self.secret_ref}'")
        return _parse_secret(raw)

    def _get_client(self) -> Any:
        if self._client is None:
            email, password = self._require_secret()
            self._client = self._client_factory(email, password)
        return self._client

    def _resolve_frame_id(self, client: Any) -> str:
        if self.frame_id:
            return self.frame_id
        frames = client.list_frames()
        if not frames:
            raise ValueError("No Skylight frames found for this account")
        self.frame_id = _extract_id(frames[0])
        return self.frame_id

    def list_profiles(self) -> list[dict[str, str]]:
        """List Skylight family-member profiles (categories) for the configured frame."""
        client = self._get_client()
        frame_id = self._resolve_frame_id(client)
        categories = client.list_categories(frame_id) or []
        profiles: list[dict[str, str]] = []
        for cat in categories:
            cat_id = str(getattr(cat, "id", "") or "").strip()
            if not cat_id:
                continue
            label = str(getattr(cat, "label", "") or "").strip() or f"Profile {cat_id}"
            color = str(getattr(cat, "color", "") or "").strip()
            profiles.append({"id": cat_id, "label": label, "color": color})
        profiles.sort(key=lambda p: p["label"].lower())
        return profiles

    def _is_auth_error(self, exc: Exception) -> bool:
        return exc.__class__.__name__ == "SkylightAuthError"

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        client = self._get_client()
        frame_id = self._resolve_frame_id(client)
        summary = str(payload.get("title", "")).strip()
        due_date = payload.get("due_date")
        assignee_id = payload.get("assignee_id")
        owner_id = payload.get("owner_id")
        category_id = (
            (self.user_category_map.get(str(assignee_id)) if assignee_id is not None else None)
            or (self.user_category_map.get(str(owner_id)) if owner_id is not None else None)
            or self.default_category_id
        )

        try:
            if remote_id is None:
                result = client.create_chore(
                    frame_id,
                    summary,
                    start=str(due_date) if due_date else None,
                    category_id=category_id,
                )
                return _extract_id(result)

            fields: dict[str, Any] = {"summary": summary}
            if due_date is not None:
                fields["start"] = str(due_date)
            if category_id is not None:
                fields["category_id"] = category_id
            result = client.update_chore(frame_id, remote_id, **fields)
            try:
                return _extract_id(result)
            except ValueError:
                return remote_id
        except Exception as exc:
            if self._is_auth_error(exc):
                raise BoardAuthError(f"Skylight auth rejected: {exc}") from exc
            raise

    def complete(self, remote_id: str) -> None:
        client = self._get_client()
        frame_id = self._resolve_frame_id(client)
        try:
            client.complete_chore(frame_id, remote_id, status="complete")
        except Exception as exc:
            if self._is_auth_error(exc):
                raise BoardAuthError(f"Skylight auth rejected: {exc}") from exc
            raise

    def delete(self, remote_id: str) -> None:
        client = self._get_client()
        frame_id = self._resolve_frame_id(client)
        try:
            client.delete_chore(frame_id, remote_id)
        except Exception as exc:
            if self._is_auth_error(exc):
                raise BoardAuthError(f"Skylight auth rejected: {exc}") from exc
            raise

    def list_chores_detailed(self, *, after: str, before: str) -> list[dict[str, Any]]:
        """Return normalized chore dicts for Skylight chores in the date window."""
        client = self._get_client()
        frame_id = self._resolve_frame_id(client)
        try:
            chores = client.list_chores(frame_id, after=after, before=before)
        except Exception as exc:
            if self._is_auth_error(exc):
                raise BoardAuthError(f"Skylight auth rejected: {exc}") from exc
            raise
        results: list[dict[str, Any]] = []
        for item in chores:
            if not isinstance(item, dict):
                continue
            raw_id = item.get("id")
            if raw_id is None:
                continue
            raw_attrs = item.get("attributes")
            attrs = raw_attrs if isinstance(raw_attrs, dict) else {}
            status = str(attrs.get("status", "")).strip()
            summary = str(attrs.get("summary", "")).strip()
            start = attrs.get("start")
            start_time = attrs.get("start_time")

            category_id: str | None = None
            raw_rels = item.get("relationships")
            if isinstance(raw_rels, dict):
                cat_rel = raw_rels.get("category")
                if isinstance(cat_rel, dict):
                    cat_data = cat_rel.get("data")
                    if isinstance(cat_data, dict) and cat_data.get("id") is not None:
                        category_id = str(cat_data["id"])
            if category_id is None and attrs.get("category_id") is not None:
                category_id = str(attrs["category_id"])

            results.append(
                {
                    "remote_id": str(raw_id),
                    "title": summary,
                    "status": status,
                    "due_date": str(start).strip()[:10] if start else None,
                    "due_time": str(start_time).strip() if start_time else None,
                    "category_id": category_id,
                }
            )
        return results

    def list_statuses(self, *, after: str, before: str) -> dict[str, str]:
        """Return ``{remote_id: status}`` for Skylight chores in the date window."""
        return {
            c["remote_id"]: c["status"]
            for c in self.list_chores_detailed(after=after, before=before)
            if c.get("status")
        }


def resolve_adapter(
    provider: str,
    *,
    secret_ref: str,
    config_json: dict[str, Any],
    skylight_enabled: bool,
) -> BoardAdapter:
    if provider == "skylight":
        if not skylight_enabled:
            return NullBoardAdapter()
        return SkylightAdapter(secret_ref=secret_ref, config_json=config_json)
    if provider == "google_calendar":
        return GoogleCalendarAdapter(secret_ref=secret_ref, config_json=config_json)
    if provider == "google_tasks":
        from app.adapters.google_tasks import GoogleTasksAdapter

        return GoogleTasksAdapter(secret_ref=secret_ref, config_json=config_json)
    if provider == "microsoft_todo":
        from app.adapters.microsoft_todo import MicrosoftToDoAdapter

        return MicrosoftToDoAdapter(secret_ref=secret_ref, config_json=config_json)
    return NullBoardAdapter()
