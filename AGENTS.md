# AGENTS.md — OpenTick Backend

Source of truth for architecture and contracts: [docs/specs/BACKEND_PRD.md](docs/specs/BACKEND_PRD.md).

## Stack & Hard Constraints
- **Python 3.14** standard build (not `3.14t`). **Do not** add `from __future__ import annotations`.
- **FastAPI + Pydantic v2 + SQLAlchemy 2.1 + `psycopg` 3** (`postgresql+psycopg://...`).
- **PostgreSQL 18**:
  - Mount Docker volume at `/var/lib/postgresql` (never `/var/lib/postgresql/data`).
  - Use `uuidv7()` in SQL DDL (`uuid.uuid7` in Python) and `scram-sha-256`.
  - Keep `VIRTUAL` generated columns strictly immutable (no `now()` or `CURRENT_DATE`).
  - Use `STORED` generated columns only when indexed (e.g. `eisenhower_quadrant`).
  - Use `RETURNING WITH (OLD AS before, NEW AS after)` on task updates that feed `sync_outbox`.
- **Sync DB by default**: use `def` route handlers and synchronous SQLAlchemy `Session` via `Depends(get_db)`. Do **not** introduce `AsyncSession` / `greenlet` in the API layer; external I/O belongs in the separate `sync-worker` process.

## Architecture & Router Boundaries
- One router module per resource under `app/routers/`: `health`, `auth`, `household`, `lists`, `tags`, `tasks`, `matrix`, `habits`, `integrations`, `imports`.
- Keep business/sync logic out of routers; put auth/crypto in `app/security.py`, request context in `app/deps.py`, and adapters/workers in dedicated modules.
- CLI (`app/cli.py`) shares `get_session_factory()` and ORM models directly with the API.

## Tenancy, Privacy & Security Invariants
- Every authenticated route takes `ctx: Annotated[RequestContext, Depends(get_ctx)]`.
- Every domain query must filter by `household_id == ctx.household_id`.
- For resources with `visibility`, enforce `(visibility == "household") | (owner_id == ctx.user_id)`; return `404` when a spouse accesses another user's private item.
- `X-Household-Id` header is verified against `household_members` in `get_ctx()` (non-members get `403`).
- `POST /auth/register` must **not** be mounted when `ALLOW_PUBLIC_SIGNUP=false`.
- Opaque bearer tokens are stored SHA-256 hashed in `sessions`; never store or log raw tokens.
- Integrations are rows in `integration_connections` (never `.env` singletons); never expose raw secrets in API responses.
- `sync-worker` runs with `replicas: 1` for Skylight token file safety.

## Verification Gate
Run after every change/phase:
```bash
uv run ruff check . && uv run ruff format --check . && uv run ty check app tests && uv run pytest
```
Keep the pytest suite 100% offline (no external network calls).
