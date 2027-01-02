# External Task Integrations (Google Tasks & Microsoft To Do / Samsung Reminders) — PRD & Design

Status: Implemented (Phases 1 & 2 shipped in `v1.1.3`)
Scope: Backend (Python 3.14 / FastAPI / PostgreSQL 18 / `sync-worker`), Web/PWA (React 19), Android (Capacitor 9)

## 1. Goals & Non-Goals

### Goals
- Add **two-way task sync** between OpenTick and:
  1. **Google Tasks (`google_tasks`)** — reuses existing Google OAuth (`GCAL_CLIENT_ID` / `GCAL_CLIENT_SECRET`), supports multiple task lists, and catches native Gemini *"Remind me to..."* requests without requiring the user to explicitly mention `"OpenTick"`.
  2. **Microsoft To Do (`microsoft_todo`)** — uses Microsoft Graph To Do API (`Tasks.ReadWrite`) and serves as the official bridge to **Samsung Reminders** (via Galaxy's built-in *Sync with Microsoft To Do*), plus Outlook and Windows To Do.
- Reuse OpenTick's existing `integration_connections`, `external_links`, `sync_outbox`, and `sync-worker` architecture.
- Prevent sync echo loops deterministically via `external_links.last_hash`.
- Enforce all tenancy, privacy, and secret-handling invariants from [AGENTS.md](../../AGENTS.md).

### Non-Goals (v1)
- Direct reverse-engineered **Samsung Cloud / Samsung Reminder** private API integration (no public API exists; Samsung updates break unofficial clients).
- Syncing OpenTick **Habits**, **Time Trackers**, or **Eisenhower Matrix** metadata beyond basic priority flags where supported.
- Real-time webhooks / push channels from Google or Microsoft (periodic polling in `sync-worker` is simpler and requires no extra public callback endpoints or subscription renewals).
- Multi-user shared-secret overrides — each household connection configures explicit owner/visibility mapping.

---

## 2. Shared Two-Way Sync Architecture

### 2.1 Existing Outbound Path (Reused)
OpenTick already drains outbound mutations through `sync_outbox`:
1. Task create / update / complete / delete writes a `sync_outbox` row for enabled `integration_connections` in the task's household.
2. `sync-worker` claims rows (`FOR UPDATE SKIP LOCKED`) and calls `BoardAdapter` ([app/adapters/base.py](../../app/adapters/base.py)):
   - `upsert(payload, remote_id=None) -> str`
   - `complete(remote_id) -> None`
   - `delete(remote_id) -> None`
3. `external_links` stores `(household_id, connection_id, provider, local_task_id, remote_id, last_hash, last_synced)`.
4. On `BoardAuthError` (remote `401`/`403`), the worker sets `auth_state = 'needs_reauth'` and stops retrying until re-authenticated.

### 2.2 New Inbound Pull Path (`TaskPullAdapter`)
Add a companion protocol in `app/adapters/base.py` for adapters that support two-way sync:

```python
@dataclass(frozen=True, slots=True)
class RemoteTask:
    remote_id: str
    title: str
    notes: str = ""
    due_date: dt.date | None = None
    due_time: dt.time | None = None
    completed: bool = False
    deleted: bool = False
    updated_at: dt.datetime | None = None


class TaskPullAdapter(Protocol):
    def list_lists(self) -> list[dict[str, str]]: ...
    def pull_changes(self, *, updated_since: dt.datetime | None = None) -> list[RemoteTask]: ...
```

### 2.3 Worker Pull Loop (`app/worker.py`)
- Run a periodic pull pass inside `sync-worker` (default every **60 seconds**, configurable via `TASK_SYNC_PULL_INTERVAL_SECONDS`).
- Runs only when `conn.enabled == True` and `conn.auth_state == 'ok'`.
- Stores cursor state (e.g., `last_pull_at` ISO timestamp) in `integration_connections.config_json`.
- **Echo-loop prevention:**
  - Compute the normalized payload hash (`compute_task_payload_hash`) for each pulled `RemoteTask`.
  - If an `external_links` row already exists and `last_hash` matches, **skip** without touching `tasks` or enqueueing `sync_outbox`.
  - When applying an inbound change directly to `tasks`, **do not** enqueue a `sync_outbox` row back to the originating `connection_id`. (Other enabled connections, such as Skylight, still receive the update.)
- **Conflict resolution (v1):** Last-write-wins using `remote.updated_at` vs `local.updated_at` (with a 2-second tolerance for API timestamp rounding).
- **Single-replica safety:** `sync-worker` remains `replicas: 1` for token file safety.

### 2.4 Database Migration (`migrations/006_task_integrations.sql`)
Expand the `ck_integrations_provider` check constraint on `integration_connections`:

```sql
ALTER TABLE integration_connections
    DROP CONSTRAINT IF EXISTS ck_integrations_provider;

ALTER TABLE integration_connections
    ADD CONSTRAINT ck_integrations_provider
    CHECK (provider IN ('skylight', 'google_calendar', 'google_tasks', 'microsoft_todo'));
```

No new tables are required; `external_links`, `sync_outbox`, and `integration_connections.config_json` already cover all required state.

---

## 3. Provider 1: Google Tasks (`google_tasks`)

### 3.1 Why Start Here
- Reuses the existing Google Cloud project and OAuth credentials (`GCAL_CLIENT_ID` / `GCAL_CLIENT_SECRET`) from [app/adapters/gcal_auth.py](../../app/adapters/gcal_auth.py).
- Immediately solves the Gemini Android implicit-routing gap: saying *"Remind me to buy milk tomorrow"* without mentioning `"OpenTick"` routes natively into Google Tasks, which `sync-worker` then pulls into OpenTick.

### 3.2 OAuth & Token Handling
- Add scope `https://www.googleapis.com/auth/tasks` (enable **Google Tasks API** in Google Cloud Console).
- Existing Google Calendar connections keep working; users re-authorize once to grant the `tasks` scope if they enable `google_tasks`.
- Store tokens atomically (`0o600`) at `/var/lib/opentick/gtasks_token.json` (or reuse the shared Google token path if unified in config).

### 3.3 Google Tasks REST Endpoints
Base URL: `https://tasks.googleapis.com/tasks/v1`

- List task lists: `GET /users/@me/lists`
- Pull changes: `GET /lists/{tasklist_id}/tasks?showCompleted=true&showHidden=true&showDeleted=true&updatedMin={rfc3339}`
- Create task: `POST /lists/{tasklist_id}/tasks`
- Update / complete task: `PATCH /lists/{tasklist_id}/tasks/{task_id}`
- Delete task: `DELETE /lists/{tasklist_id}/tasks/{task_id}`

### 3.4 Field Mapping & Known Quirks

| OpenTick Field | Google Tasks Field | Notes |
| :--- | :--- | :--- |
| `title` | `title` | Direct 1:1 string. |
| `notes` | `notes` | Direct 1:1 string. |
| `due_date` | `due` | Formatted as `YYYY-MM-DDT00:00:00.000Z`. |
| `due_time` | *(not supported by API)* | **Quirk:** Google Tasks API strips time-of-day from `due` even though the UI displays it. Inbound pulls must preserve an existing local `due_time` when the `due_date` is unchanged. |
| `completed_at` | `status` (`completed` / `needsAction`) + `completed` | Direct boolean mapping. |
| `deleted` | `deleted: true` | Inbound deletion removes/completes per config (default: archive/soft-delete or delete task). |
| `list_id` | `tasklist_id` | Mapped via `config_json["list_id"]` (OpenTick list) and `config_json["remote_list_id"]`. |

---

## 4. Provider 2: Microsoft To Do (`microsoft_todo`) — Samsung Reminders Bridge

### 4.1 How Samsung Reminders Connects
Samsung Reminders provides a native, official bidirectional sync with **Microsoft To Do**:

```
Samsung Reminders  ↔  Microsoft To Do  ↔  Microsoft Graph API  ↔  OpenTick (sync-worker)
```

User setup on Galaxy phone:
1. Open **Samsung Reminder → Settings → Sync with Microsoft To Do**.
2. Sign in with a Microsoft account (personal, work, or school) and pick the synced list.
3. Connect that same Microsoft account in OpenTick **Settings → Integrations → Microsoft To Do**.

### 4.2 OAuth & Config
New optional env vars in `app/config.py` / `.env.example`:
- `MS_TODO_CLIENT_ID` — Entra ID / Azure app registration (personal + organizational accounts)
- `MS_TODO_CLIENT_SECRET` — confidential client secret (or public PKCE flow)
- `MS_TODO_TENANT` — defaults to `common`

Scopes: `Tasks.ReadWrite offline_access User.Read`
Token file: `/var/lib/opentick/ms_todo_token.json` (mode `0o600`, atomic write, identical pattern to `gcal_auth.py`).

### 4.3 Microsoft Graph REST Endpoints
Base URL: `https://graph.microsoft.com/v1.0`

- List task lists: `GET /me/todo/lists`
- Delta pull changes: `GET /me/todo/lists/{list_id}/tasks/delta` (preferred over full scans; stores `@odata.deltaLink` in `config_json["delta_link"]`)
- Create task: `POST /me/todo/lists/{list_id}/tasks`
- Update / complete task: `PATCH /me/todo/lists/{list_id}/tasks/{task_id}`
- Delete task: `DELETE /me/todo/lists/{list_id}/tasks/{task_id}`

### 4.4 Field Mapping & Known Quirks

| OpenTick Field | Microsoft Graph To Do Field | Notes |
| :--- | :--- | :--- |
| `title` | `title` | Direct 1:1 string. |
| `notes` | `body.content` (`contentType: "text"`) | Plain text only. |
| `due_date` / `due_time` | `dueDateTime` / `reminderDateTime` | Graph supports full datetime + timezone (`UTC` converted to household TZ). |
| `completed_at` | `status` (`completed` / `notStarted`) | Direct mapping. |
| `importance` | `importance` (`high` / `normal`) | `importance=1` ↔ `"high"`. |
| `deleted` | `@removed` in delta response | Handled natively by Graph delta queries. |

**Samsung Reminder caveats:**
- Samsung Reminder only syncs **one** Microsoft To Do list at a time (recommended: map that list to OpenTick's `Inbox` or a dedicated `Reminders` list).
- Samsung-specific metadata (Bixby deep links, call-log links, image attachments) may arrive as plain text or be omitted by Samsung's sync layer.

---

## 5. Configuration & Privacy Semantics

Each `integration_connections` row stores non-secret settings in `config_json`:

```json
{
  "remote_list_id": "...",
  "remote_list_name": "Tasks",
  "local_list_id": "<uuid>",
  "default_owner_id": "<uuid>",
  "default_visibility": "private",
  "sync_direction": "two_way",
  "pull_interval_seconds": 60,
  "last_pull_at": "2027-01-02T15:30:00Z"
}
```

- **Privacy invariant:** Inbound tasks default to `default_visibility = "private"` and `owner_id = default_owner_id` (so personal phone reminders do not leak into a spouse's view unless explicitly configured as `"household"`).
- **Secret handling:** OAuth tokens and client secrets are never returned by API endpoints or logged. API responses expose only `enabled`, `auth_state`, mapped list names, and `last_pull_at`.

---

## 6. API & UI Surface

- **Backend routes (`app/routers/integrations.py`):**
  - `GET /integrations/{connection_id}/remote-lists` — list available Google Tasks / Microsoft To Do lists for the dropdown picker (mirrors Skylight's `skylight-profiles` endpoint).
  - `POST /integrations/{connection_id}/sync-now` — trigger an immediate pull pass (or queue a one-shot flag picked up by `sync-worker`).
  - OAuth start/callback helpers matching the existing `gcal_auth` flow.
- **Frontend (`web/src/features/SettingsView.tsx`):**
  - Add **Google Tasks** and **Microsoft To Do** cards under Integrations with:
    - Connect / Re-authorize / Disconnect button
    - Remote list dropdown → OpenTick list dropdown
    - Default visibility toggle (`Mine (private)` / `Household`)
    - Status badge (`ok` / `needs_reauth` / `disabled`) and last synced timestamp

---

## 7. Verification & Testing Strategy

- All pytest tests remain **100% offline** using `httpx.MockTransport` (same pattern as [tests/test_ai.py](../../tests/test_ai.py)).
- Test matrix:
  1. Outbound `upsert` / `complete` / `delete` payload serialization for both adapters.
  2. Inbound pull creates new OpenTick task with configured `owner_id` / `visibility` and writes `external_links`.
  3. Inbound pull skips unchanged tasks when `last_hash` matches (no echo loop, no `sync_outbox` enqueue back to source connection).
  4. Google Tasks inbound pull preserves existing local `due_time` when `due_date` is unchanged.
  5. Microsoft Graph `@removed` delta handling and `@odata.deltaLink` persistence.
  6. `401`/`403` trips `auth_state = 'needs_reauth'`.

---

## 8. Rollout Phases

- **Phase 1 — Pull Framework + Google Tasks:**
  - Migration `006_task_integrations.sql`.
  - `TaskPullAdapter` protocol in `app/adapters/base.py` and pull loop in `app/worker.py`.
  - `app/adapters/google_tasks.py` + `auth/tasks` scope in `gcal_auth.py`.
  - Offline tests + Settings UI card.
- **Phase 2 — Microsoft To Do (Samsung Reminders Bridge):**
  - `app/adapters/ms_todo_auth.py` + `app/adapters/microsoft_todo.py` with Graph delta sync.
  - Settings UI card + brief Samsung Reminder setup guide.
- **Phase 3 — Polish:**
  - Manual **Sync now** button.
  - Optional push notification when an inbound task is created from an external service.

---

## 9. Decisions (Confirmed)

1. **Default visibility for inbound tasks:** Default to `private` (owned by the connecting user), with a toggle to switch to `household`.
2. **Remote deletions:** When a task is deleted remotely in Google Tasks / Microsoft To Do, **delete** the local OpenTick task.
3. **List mapping in v1:** Single mapped list per connection (defaulting to `Inbox` on OpenTick).

---

## 10. Implementation Notes & Follow-ups

### Shipped Deviations / Real-World Fixes
- **Initial pull skips already-completed tasks** (`e2c4181`): prevents importing years of historical completed Google Tasks on first sync.
- **Microsoft To Do `reminderDateTime` fallback** (`67e4fc0`): Samsung Reminder syncs reminder dates/times inside `reminderDateTime` rather than `dueDateTime`. Outbound pushes also set `isReminderOn: true` + `reminderDateTime` when a task has both `due_date` and `due_time`.
- **Frontend polling** (`cb18c11`): `TasksView`, `MatrixView`, and `CalendarView` poll every 30s (matching `sync-worker`) while visible.
- **Migration constraint name** (`161d7f9`): PostgreSQL auto-named the original constraint `integration_connections_provider_check`; migration `006` drops both names.

### Potential Follow-ups (Phase 3 / Backlog)
- **Outbound connection filtering:** Optionally restrict `enqueue_outbox_for_connections` so `household` Skylight chores don't automatically push into personal `microsoft_todo` / `google_tasks` lists.
- **Double-notification toggle:** Add a config flag to omit `isReminderOn: true` on outbound Microsoft To Do pushes when OpenTick should be the sole notifier for timed tasks.
- **Manual `Sync now` button:** Trigger an immediate inbound pull pass from Settings instead of waiting up to 30 seconds.
- **Inbound push notification:** Optional Web Push / Android notification when a new task lands from an external integration.
