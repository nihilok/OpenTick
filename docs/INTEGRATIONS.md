# Integrations Setup Guide

OpenTick supports optional external integrations managed by `sync-worker` (single replica) and configured per household via `integration_connections`. All credentials stay in `.env` or `0600` token files — never exposed in API responses or logs.

---

## Quick Overview

| Integration | Provider Key | Direction | Auth CLI |
| :--- | :--- | :--- | :--- |
| **Google Calendar** | `google_calendar` | Two-way (events/tasks) | `opentick gcal-auth` |
| **Google Tasks** | `google_tasks` | Two-way (single mapped list) | `opentick gtasks-auth` |
| **Microsoft To Do** *(bridges Samsung Reminders)* | `microsoft_todo` | Two-way (Graph delta sync) | `opentick ms-todo-auth` |
| **Skylight Calendar** | `skylight` | Two-way (chores + profile linking) | `opentick skylight-auth` |
| **Remote MCP / Gemini Connected Apps** | *(OAuth 2.1 + `/mcp`)* | Tool calls from Gemini / MCP clients | OAuth login form |

> **Task sync defaults (`google_tasks` & `microsoft_todo`):**
> - Inbound tasks default to **`private`** visibility in **`Inbox`** (toggleable to **`household`** in **Sync & Import → Integrations**).
> - Initial sync **skips already-completed** remote tasks so old history doesn't flood your Inbox.
> - Deleting a synced task remotely **deletes** the linked OpenTick task.
> - On remote `401`/`403`, `sync-worker` sets `auth_state = 'needs_reauth'` and pauses retries until re-authorized.

---

## 1. Google Calendar & Google Tasks

Both integrations share the same Google Cloud project, OAuth credentials, and token file (`/var/lib/opentick/gcal_token.json`).

### 1.1 Google Cloud Console Setup
1. Create or open your project in [Google Cloud Console](https://console.cloud.google.com/).
2. Enable the APIs you need:
   - **Google Calendar API**
   - **Google Tasks API** (`APIs & Services → Library → Google Tasks API → Enable`)
3. Under **Google Auth Platform → Clients**, create an OAuth client (Desktop/Web) with redirect URI `http://127.0.0.1:8765/callback`.
4. Add your credentials to `.env`:
   ```env
   GCAL_CLIENT_ID=your-client-id.apps.googleusercontent.com
   GCAL_CLIENT_SECRET=your-client-secret
   ```

### 1.2 Authorize on the Server
Run once interactively (grants both Calendar and Tasks scopes):
```bash
docker compose exec -it api uv run opentick gtasks-auth
```
Open the printed URL in your browser, approve access, and paste back the full `http://127.0.0.1:8765/callback?...` URL.

### 1.3 Enable the Connection Row
```bash
docker compose exec -it api uv run opentick add-integration \
  --household-id "$HH_ID" \
  --provider google_tasks \
  --secret-ref GCAL_CLIENT_ID \
  --config-json '{"remote_list_id":"@default","default_visibility":"private"}'
```
Then open **Sync & Import → Integrations → Google Tasks → Pick list** to choose the exact remote list (e.g. `My Tasks` or `Work`).

> **Known API quirk:** Google Tasks API strips time-of-day from `due` (even though the Google Tasks UI shows it). OpenTick preserves your existing local `due_time` whenever the `due_date` is unchanged.

---

## 2. Microsoft To Do & Samsung Reminders

Samsung Reminders has no public API, so OpenTick connects through Samsung's official bidirectional sync with **Microsoft To Do** using Microsoft Graph (`Tasks.ReadWrite`).

```
Samsung Reminders  ↔  Microsoft To Do  ↔  Microsoft Graph API  ↔  OpenTick
```

### 2.1 Azure / Entra ID App Registration
> **Important:** Microsoft deprecated creating app registrations directly on a bare personal Microsoft account. You need an Entra ID directory (e.g., via the free [Azure account](https://azure.microsoft.com/en-us/pricing/purchase-options/azure-account) — App Registrations and Graph To Do calls are free).

1. Sign in to the [Azure Portal](https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade).
2. Switch to your **Default Directory** (top-right account menu → **Switch directory**).
3. Click **+ New registration**:
   - **Name:** `OpenTick`
   - **Supported account types:** **Any Entra ID Tenant + Personal Microsoft accounts** *(required to sign in with a personal Microsoft account)*
   - **Redirect URI:** **Mobile and desktop applications** → `http://127.0.0.1:8765/callback` *(public PKCE client — no client secret required)*
4. If Azure rejects changing **Supported account types** with `Property api.requestedAccessTokenVersion is invalid`:
   - Open **Manage → Manifest**, set `"requestedAccessTokenVersion": 2` inside `"api": { ... }` (and `"signInAudience": "AzureADandPersonalMicrosoftAccount"`), click **Save**.
5. Under **Manage → API permissions → + Add a permission → Microsoft Graph → Delegated permissions**, add:
   - `Tasks.ReadWrite`
   - `offline_access` *(found under **OpenId permissions**)*
   - `User.Read`
6. Copy the **Application (client) ID** from **Overview**.

### 2.2 Configure & Authorize on the Server
Add to `.env`:
```env
MS_TODO_CLIENT_ID=your-application-client-id
MS_TODO_CLIENT_SECRET=
MS_TODO_TENANT=common
```
Restart `api` and `sync-worker`, then run:
```bash
docker compose exec -it api uv run opentick ms-todo-auth
```
Sign in with your personal Microsoft account and paste back the full `http://127.0.0.1:8765/callback?...` URL.

### 2.3 Link Samsung Reminders (Galaxy Phone)
1. Open **Samsung Reminder → Settings → Sync with Microsoft To Do**.
2. Sign in with the same Microsoft account and choose your synced list (typically **`Tasks`**).
3. In OpenTick **Sync & Import → Integrations → Microsoft To Do → Pick list**, select **`Tasks`**.

> **Samsung Reminder quirk:** Samsung only syncs **one** Microsoft To Do list at a time, and Samsung-specific metadata (Bixby deep links, attachments) may arrive as plain text or be omitted.

---

## 3. Skylight Calendar

1. Set in `.env`:
   ```env
   SKYLIGHT_ENABLED=true
   SKYLIGHT_HOME_SECRET=email@example.com:password
   ```
2. Complete the one-time MFA login (keep `sync-worker` at `replicas: 1`):
   ```bash
   docker compose exec -it api uv run opentick skylight-auth
   ```
3. Add the `skylight` connection row via `opentick add-integration --provider skylight --secret-ref SKYLIGHT_HOME_SECRET`.
4. Link household members to Skylight profiles by name in **Sync & Import → Household Members**.

---

## 4. Gemini Connected Apps (Remote MCP Server)

OpenTick exposes a stateless **Streamable HTTP MCP** endpoint at `POST /mcp` protected by **OAuth 2.1 (PKCE `S256`)**, reusing the same AI tools (`create_task`, `create_habit`, `log_time`, `list_today_tasks`, `get_habit_streaks`, `get_time_summary`).

### 4.1 Environment Variables
Add to `.env` (restart `api` after editing):
```env
OPENTICK_PUBLIC_URL=https://opentick.example.com
OPENTICK_OAUTH_CLIENT_ID=opentick-gemini
OPENTICK_OAUTH_CLIENT_SECRET=<generate-a-long-random-secret>
```

### 4.2 Reverse Proxy (Nginx)
Proxy `/mcp`, `/oauth/`, and `/.well-known/oauth-*` to the `api` container (port `8000`) alongside `/api/v1/`:
```nginx
location = /mcp {
    proxy_pass http://<api-host>:8000/mcp;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_http_version 1.1;
    proxy_buffering off;
}

location /oauth/ {
    proxy_pass http://<api-host>:8000/oauth/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_http_version 1.1;
}

location /.well-known/oauth- {
    proxy_pass http://<api-host>:8000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_http_version 1.1;
}
```

### 4.3 Connect in Gemini
1. Open [gemini.google.com/devmode](https://gemini.google.com/devmode) and click **+ Create new**.
2. Enter:
   - **MCP server URL:** `https://opentick.example.com/mcp`
   - **Additional settings → Client ID:** `opentick-gemini`
   - **Additional settings → Client secret:** value of `OPENTICK_OAUTH_CLIENT_SECRET`
3. Sign in with your OpenTick email and password on the authorization screen.

> **Routing note:** Gemini currently tends to attach custom MCP tools only when you explicitly mention `"OpenTick"` (or `@OpenTick`) in the prompt. Enabling the **Google Tasks** integration above lets implicit *"Remind me to..."* requests flow into OpenTick automatically too.
