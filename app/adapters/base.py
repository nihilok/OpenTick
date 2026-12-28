from typing import Any, Protocol


class BoardAuthError(Exception):
    """Raised on remote 401/403 authentication or authorization failures."""


class BoardAdapter(Protocol):
    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str: ...

    def complete(self, remote_id: str) -> None: ...

    def delete(self, remote_id: str) -> None: ...


class NullBoardAdapter:
    """No-op adapter used when an integration is disabled (e.g. SKYLIGHT_ENABLED=false)."""

    def upsert(self, payload: dict[str, Any], *, remote_id: str | None = None) -> str:
        if remote_id is not None:
            return remote_id
        entity_id = payload.get("id", "noop")
        return f"noop:{entity_id}"

    def complete(self, remote_id: str) -> None:
        return None

    def delete(self, remote_id: str) -> None:
        return None
