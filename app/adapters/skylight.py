import os
from typing import Any

from app.adapters.base import BoardAdapter, BoardAuthError, NullBoardAdapter


class SkylightAdapter:
    """Seam for pyskylight integration.

    Reads credentials strictly from the env var named by ``secret_ref``.
    Single-replica worker deployment is required for Skylight token file safety.
    """

    def __init__(self, *, secret_ref: str, config_json: dict[str, Any]) -> None:
        self.secret_ref = secret_ref
        self.config_json = config_json
        self.frame_id = str(config_json.get("frame_id", ""))

    def _require_secret(self) -> str:
        secret = os.environ.get(self.secret_ref, "")
        if not secret:
            raise BoardAuthError(f"Missing secret for ref '{self.secret_ref}'")
        return secret

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        self._require_secret()
        # Placeholder seam for live pyskylight client call in production deployment.
        raise NotImplementedError("Live pyskylight client is not configured in this build")

    def complete(self, remote_id: str) -> None:
        self._require_secret()
        raise NotImplementedError("Live pyskylight client is not configured in this build")

    def delete(self, remote_id: str) -> None:
        self._require_secret()
        raise NotImplementedError("Live pyskylight client is not configured in this build")


class GoogleCalendarAdapter:
    """Seam for Google Calendar two-way bridge."""

    def __init__(self, *, secret_ref: str, config_json: dict[str, Any]) -> None:
        self.secret_ref = secret_ref
        self.config_json = config_json
        self.calendar_id = str(config_json.get("calendar_id", "primary"))

    def _require_secret(self) -> str:
        secret = os.environ.get(self.secret_ref, "")
        if not secret:
            raise BoardAuthError(f"Missing secret for ref '{self.secret_ref}'")
        return secret

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        self._require_secret()
        raise NotImplementedError("Live Google Calendar client is not configured in this build")

    def complete(self, remote_id: str) -> None:
        self._require_secret()
        raise NotImplementedError("Live Google Calendar client is not configured in this build")

    def delete(self, remote_id: str) -> None:
        self._require_secret()
        raise NotImplementedError("Live Google Calendar client is not configured in this build")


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
    return NullBoardAdapter()
