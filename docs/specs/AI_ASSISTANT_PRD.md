# AI Assistant & Voice Capture — Product Requirements & Design

Status: Implemented (Phases 1–3 shipped in `v1.1.0`; Remote MCP/OAuth 2.1 added in `v1.1.3`)
Scope: Backend (Python 3.14 / FastAPI / PostgreSQL 18), Web/PWA (React 19), Android (Capacitor 9)

## 1. Goals & Non-Goals

### Goals
- **One-tap capture** anywhere in OpenTick (mobile and desktop) for creating tasks, creating habits, and logging time via natural language.
- **Voice-first UX** with seamless text fallback, designed to turn a quick spoken sentence (e.g., *"Remind me to call the plumber tomorrow at 9am, urgent"*, *"New daily habit to stretch for 10 minutes at 7am"*, *"Log 2.5 hours on Overtime today for deployment"*) into structured OpenTick records.
- **Bring Your Own Key (BYOK)**: users supply their own LLM API key. No OpenTick-hosted proxy or subscription required.
- **Provider-agnostic architecture**: clean adapter interface supporting **Gemini** (Phase 1 / default), **Anthropic**, and **OpenAI** (subsequent phases).
- **Respect existing tenancy, privacy, and sync invariants**: all agent-triggered writes go through the exact same domain logic, `household_id` scoping, `visibility` rules, and `sync_outbox` triggers as normal API endpoints.

### Non-Goals (v1)
- Open-ended chat / conversational memory across sessions. This is a **capture & execute** assistant, not a chatbot.
- Destructive actions (`delete_task`, `delete_habit`, `delete_time_tracker`).
- Reading or modifying other household members' `private` items.
- Automatic background execution from wake words or home-screen widgets (candidate for a later Android phase).

---

## 2. User Experience (UX)

### 2.1 Entry Point: One-Click Capture Button
- Add a single, prominent **Capture** button (mic/sparkle icon) accessible from `AppShell`:
  - **Mobile**: floating action button (FAB) positioned cleanly above the bottom nav bar (never overlapping it inside the locked `100dvh` layout), or a dedicated central button option in the customizable bottom nav.
  - **Desktop**: button in the top bar / sidebar, plus keyboard shortcut (e.g. `Cmd/Ctrl+K` or `Shift+Space`).
- Only shown (or shows a gentle *"Set up AI key in Settings"* prompt) when no AI provider key is configured yet.

### 2.2 Voice-First Bottom Sheet
Tapping the button opens a compact bottom sheet (consistent with `TaskCreateSheet` and `TaskEditorModal`):

1. **Listening state (default when opened via tap on mic)**:
   - Immediately starts listening if voice permission is granted and the platform supports STT.
   - Displays a live waveform/pulse indicator, streaming interim transcript text, and a **Stop & Send** button.
   - Quiet **type instead** focus affordance if the user wants to type without speaking.
2. **Typing state**:
   - Auto-focused single-line/expandable input with concise placeholder examples (*"Buy milk tomorrow 5pm"*, *"Log 2h on Freelance"*, *"Daily habit: read 20 pages"*).
   - Submit with `Enter` or the Send button.
3. **Working state**:
   - Brief inline spinner with *"Thinking…"* (target p95 < 2–3s with Gemini Flash).
4. **Result / Receipt state**:
   - Shows a short confirmation summary plus structured **action cards** for every tool call executed, e.g.:
     - Task card: title, list, due date/time, quadrant badge (`Q1`–`Q4`), repeat rule.
     - Habit card: name, frequency, reminder times.
     - Time log card: tracker name, date, hours logged (and new daily total if additive).
   - Each card includes:
     - **Edit** → opens the existing `TaskEditorModal` / `HabitEditorModal` / navigates to `TimeTrackersView`.
     - **Undo** → deletes/reverts the just-created item or restores the previous time entry value.
   - If the agent needs clarification (e.g., *"You have two trackers named Work — which one?"* or missing info), it displays the concise question with quick-reply chips and keeps the input ready for a follow-up.
   - Tapping outside or **Done** closes the sheet immediately.

### 2.3 Voice Input Strategy (Web/PWA vs. Android)
| Platform | Primary Input | Fallback |
| --- | --- | --- |
| **Desktop / Mobile Web (Chromium)** | Browser Web Speech API (`SpeechRecognition`) | Text input |
| **Android (Capacitor 9)** | Native Android `SpeechRecognizer` via a small Capacitor plugin method (reliable offline/online, no browser quirks) — *or* `MediaRecorder` audio upload to the backend when using Gemini | Text input |
| **iOS / Firefox (no Web Speech API)** | `MediaRecorder` audio clip sent directly to provider (Gemini supports native audio input; OpenAI supports transcription via Whisper/GPT-4o-transcribe) | Text input |

> **Recommendation**: Start Phase 1 with Web Speech API + text input on web, and add native Android `SpeechRecognizer` (or audio-blob upload for Gemini) in Phase 2 so the S25 Ultra experience is rock-solid.

---

## 3. Architecture & Provider Abstraction

### 3.1 Where API Calls Live
- **Proxy through the OpenTick backend** (`POST /api/v1/ai/capture`), *not* directly from the browser/WebView to Gemini/Anthropic/OpenAI.
  - **Why**: Keeps API keys encrypted at rest on the server instead of sitting in `localStorage`, avoids CORS differences across providers, reuses server-side validation/tenancy/`sync_outbox`, and keeps the frontend thin and provider-agnostic.
  - **Sync constraint**: Per `AGENTS.md`, API routes use synchronous SQLAlchemy sessions (`def` handlers + `Depends(get_db)`). Use synchronous `httpx.Client` with explicit timeouts (e.g., 20s) for provider calls — no `AsyncSession` or `greenlet`.

### 3.2 Provider Interface (`app/ai/providers.py`)
Define a small, uniform protocol/ABC so adding Anthropic or OpenAI requires **zero changes** to the agent loop or router:

```python
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters_schema: dict[str, Any]  # JSON Schema (draft-07 subset)


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class AgentMessage:
    role: Literal["user", "assistant", "tool"]
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None
    tool_name: str | None = None


@dataclass(frozen=True)
class ProviderResponse:
    text: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)


class AIProvider(Protocol):
    provider_name: str
    default_model: str

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[AgentMessage],
        tools: list[ToolDefinition],
        api_key: str,
        model: str | None = None,
        timeout_s: float = 20.0,
    ) -> ProviderResponse: ...
```

### 3.3 Provider Implementations
Use lightweight direct HTTP calls via `httpx` (already installed in dev; promote to runtime dep or use stdlib/httpx) rather than pulling in three heavy vendor SDKs:

| Provider | Module | Default Model (configurable) | Endpoint / Format |
| --- | --- | --- | --- |
| **Gemini** *(Phase 1)* | `app/ai/gemini.py` | `gemini-3.5-flash-lite` | `POST generativelanguage.googleapis.com/v1beta/models/{model}:generateContent` |
| **Anthropic** *(Phase 3)* | `app/ai/anthropic.py` | `claude-haiku-5-5` | `POST api.anthropic.com/v1/messages` |
| **OpenAI** *(Phase 3)* | `app/ai/openai.py` | `gpt-6-luna` | `POST api.openai.com/v1/responses` (or `/v1/chat/completions`) |

> **Pricing note (Jan 2027):** `gemini-3.5-flash-lite` is the current Gemini Flash-Lite default (~$0.30/1M input, $2.50/1M output; `gemini-2.5-flash-lite` is no longer available to new users). `claude-haiku-5-5` and `gpt-6-luna` sit at ~$0.10/1M input, $0.50/1M output. Users can still override the model per provider in Settings.

Each adapter maps:
- `ToolDefinition` → provider-native tool declaration schema.
- `AgentMessage` history → provider-native message array.
- Provider response → normalized `ProviderResponse(text, tool_calls, usage)`.
- Provider HTTP errors (401 invalid key, 429 rate limit, 5xx, timeout) → typed `AIProviderError` mapped to clean HTTP status codes (`401`/`422`/`502`/`504`) without ever leaking the API key.

Optional future enhancement: optional `transcribe_audio(...)` method on the protocol for voice clips on browsers without `SpeechRecognition`.

---

## 4. Agent Loop & Tool Contracts

### 4.1 Execution Loop (`app/ai/agent.py`)
A bounded, deterministic loop (**max 4 iterations**, default 1–2):
1. Build a compact **household context block** injected into the system prompt so the model rarely needs extra lookup round-trips:
   - Current local date, time, day of week, and household timezone (`households.timezone`, e.g., `Europe/London`).
   - Current user's `display_name` and `id`.
   - Visible lists (`id`, `name`, `visibility`).
   - Visible time trackers (`id`, `name`, `unit`, `visibility`).
   - Household members (`id`, `display_name`) for task assignment.
2. Call `provider.generate(...)` with `system_prompt`, `messages`, and `TOOL_DEFINITIONS`.
3. If the response contains `tool_calls`:
   - Validate arguments with Pydantic.
   - Execute each tool via the **existing domain/service layer** inside the request's DB session, enforcing `ctx.household_id` and `visibility` rules.
   - Append tool results as `AgentMessage(role="tool", ...)` and record structured `ExecutedAction` receipts for the UI.
   - Loop back so the provider can emit a short natural-language confirmation (e.g., *"Added 'Buy milk' to Groceries for tomorrow at 17:00."*).
4. Return `CaptureResponse(reply, actions, needs_clarification)`.

### 4.2 Tools (v1)

#### 1. `create_task`
Creates a task in OpenTick (and enqueues `sync_outbox` for Skylight just like `POST /api/v1/tasks`).
- `title` (`str`, required)
- `notes` (`str`, optional, default `""`)
- `list_name` or `list_id` (optional; defaults to `Inbox`)
- `assignee_name` or `assignee_id` (optional; defaults to current user)
- `visibility` (`"household" | "private"`, default `"household"`)
- `urgency` (`0 | 1`, default `0`)
- `importance` (`0 | 1`, default `0`)
- `due_date` (`YYYY-MM-DD`, optional)
- `due_time` (`HH:MM`, optional)
- `repeat_rule` (`{ freq: "daily" | "weekly" | "weekdays", days?: int[] }`, optional)
- `tag_names` (`list[str]`, optional)

#### 2. `create_habit`
Creates a new habit with optional frequency and alert times.
- `name` (`str`, required)
- `visibility` (`"private" | "household"`, default `"private"`)
- `kind` (`"positive" | "avoid"`, default `"positive"`)
- `target_type` (`"boolean" | "numeric"`, default `"boolean"`)
- `target_value` (`number`, optional)
- `frequency_type` (`"daily" | "weekly" | "weekdays"`, default `"daily"`)
- `reminder_times` (`list[str]`, optional `HH:MM` entries stored in `frequency_config.reminders` — maps natural phrases like *"in the morning and afternoon"* to sensible defaults such as `["09:00", "14:00"]`, editable later in `HabitEditorModal`)

#### 3. `log_time`
Logs time against an existing `time_trackers` row for a given date.
- `tracker_id` or `tracker_name` (required; fuzzy/case-insensitive match scoped to visible trackers; if ambiguous, return an error asking the model to clarify)
- `entry_date` (`YYYY-MM-DD`, optional; defaults to today in household timezone)
- `hours` (`number >= 0`, required)
- `mode` (`"add" | "set"`, default `"add"` — e.g. *"log another 1.5 hours"* adds to the existing entry; *"set today's hours to 8"* replaces it)
- `note` (`str`, optional)

> Returning `previous_hours` and `previous_note` in the `ExecutedAction` receipt allows one-tap **Undo** on the frontend.

### 4.3 System Prompt Rules
- Be concise: execute the requested action(s) immediately when unambiguous; do not ask redundant confirmation questions.
- Resolve relative dates (*"tomorrow"*, *"next Friday"*, *"in 2 hours"*) using the provided current local timestamp and timezone.
- Multiple actions in one utterance are supported (e.g., *"Add 'send invoice' to Work for Friday and log 3 hours on Client A today"*).
- If a requested tracker does not exist, ask whether to pick one of the existing trackers instead of inventing one.
- Never claim an action succeeded unless the tool returned `ok: true`.

---

## 5. Data Model & Secret Storage

### 5.1 AI Settings Table (`migrations/005_ai_settings.sql`)
AI keys are **per-user** by default, with an **optional household-sharing flag** so a household owner can share a single API key with other members:

```sql
CREATE TABLE user_ai_settings (
    id UUID PRIMARY KEY DEFAULT uuidv7(),
    household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider TEXT NOT NULL CHECK (provider IN ('gemini', 'anthropic', 'openai')),
    model TEXT NOT NULL DEFAULT '',
    api_key_encrypted BYTEA NOT NULL,
    api_key_hint TEXT NOT NULL DEFAULT '', -- last 4 chars only, e.g. '...9xKp'
    share_with_household BOOLEAN NOT NULL DEFAULT false,
    enabled BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (household_id, user_id, provider)
);
```

- **Key resolution order**: When running `POST /api/v1/ai/capture`, prefer the requesting user's own enabled key for the provider; if none exists, fall back to an enabled key in the same `household_id` with `share_with_household = true` (only household `owner`s may toggle `share_with_household`).
- **Encryption at rest**: Encrypt API keys using Fernet (`cryptography` package) in `app/security.py`, keyed by a new env var `OPENTICK_ENCRYPTION_KEY`. Keep it optional at server startup so upgrades without AI configured do not break; saving/using AI keys returns a clear error until it is set. Provide `opentick generate-key` in `app/cli.py`.
- **Zero raw secret exposure**: API responses only return `has_api_key: bool`, `api_key_hint` (e.g., `...9xKp`), `provider`, `model`, `share_with_household`, `is_shared_from_household`, and `enabled`. Never log API keys or full request payloads containing keys.

---

## 6. API Endpoints (`app/routers/ai.py`)

All endpoints require `ctx: Annotated[RequestContext, Depends(get_ctx)]`.

| Method & Path | Purpose |
| --- | --- |
| `GET /api/v1/ai/settings` | List current user's configured providers (no raw keys). |
| `PUT /api/v1/ai/settings/{provider}` | Create/update provider config (`api_key`, `model`, `enabled`). Validates provider name. |
| `DELETE /api/v1/ai/settings/{provider}` | Remove saved key and settings for that provider. |
| `POST /api/v1/ai/settings/{provider}/test` | Lightweight ping/model-check to verify the API key works before saving or using. |
| `POST /api/v1/ai/capture` | Accepts `{ text, provider?, conversation? }` (and optionally audio in Phase 2). Runs the agent loop and returns `{ reply, actions, needs_clarification, conversation }`. |

---

## 7. Security, Privacy & Reliability
- **Rate / cost guardrails**: Bound tool iterations (max 4), max input length (e.g., 2,000 chars), and HTTP timeout (20s).
- **Prompt injection resistance**: Only execute allow-listed tools scoped to `ctx.household_id` and `ctx.user_id`. Never let the LLM pass arbitrary `household_id` or `owner_id` values.
- **No external calls in tests**: Unit and integration tests mock `httpx` / inject a `FakeAIProvider` implementing `AIProvider`, keeping `pytest` 100% offline.
- **Privacy disclosure in Settings**: Clearly note in the AI Settings UI that the text you speak/type — along with minimal household context (list names, tracker names, member display names) — is sent to the configured AI provider using your own key.

---

## 8. Implementation Phases

### Phase 1 — Backend Foundation + Gemini + Web/PWA Text & Web Speech Capture
1. Add `migrations/005_ai_settings.sql`, ORM model `UserAISettings`, and encryption helpers in `app/security.py`.
2. Add `OPENTICK_ENCRYPTION_KEY` to `app/config.py` and `.env.example`.
3. Add `app/ai/providers.py` (`AIProvider` protocol), `app/ai/gemini.py`, `app/ai/tools.py`, and `app/ai/agent.py`.
4. Extract thin shared helper functions where needed from `tasks.py`, `habits.py`, and `time_trackers.py` so both routers and AI tools call the exact same creation/logging logic (including `sync_outbox`).
5. Add `app/routers/ai.py` and register in `app/main.py`.
6. Offline `pytest` suite with a `FakeAIProvider` covering tool execution, tenancy/visibility isolation, undo data, ambiguous tracker handling, and API key masking.
7. Frontend:
   - Regenerate OpenAPI types (`gen:api`).
   - Add **AI Assistant** section in `SettingsView.tsx` (select provider, paste key, optional model override, **Test Key**, **Remove**).
   - Add `AICaptureSheet.tsx` + `AppShell` floating capture button with Web Speech API + text input + action cards with **Edit** / **Undo**.

### Phase 2 — Native Android Voice Polish
1. Add native Android `SpeechRecognizer` (or `MediaRecorder` audio clip upload to Gemini) inside `web/android/` Capacitor plugin so voice capture works reliably on Android WebView (S25 Ultra).
2. Add optional haptic feedback on listen start/stop and completion chime.

### Phase 3 — Additional Providers & Refinements
1. Implement `app/ai/anthropic.py` and `app/ai/openai.py` behind the same `AIProvider` protocol.
2. Add optional **read/query** tools (`list_today_tasks`, `get_habit_streaks`, `get_time_summary`) if users want quick spoken status checks.
3. Optional confirmation preview toggle (*"Ask before saving"* vs. *"Save immediately with Undo"*).

---

## 9. Decisions Recorded
1. **Per-user with optional household sharing**: Keys live in `user_ai_settings` per user by default; household owners can toggle `share_with_household` so members without their own key fall back to the shared key.
2. **Default save mode**: Execute immediately on capture and show **Undo / Edit** receipt cards (fastest for voice; users can edit or undo later).
3. **Habit reminders**: `create_habit` accepts multiple `HH:MM` reminder times (including natural phrases like *"in the morning and afternoon"* mapped to sensible defaults).
4. **Encryption dependency**: Add `cryptography` (Fernet) with an optional `OPENTICK_ENCRYPTION_KEY` env var (required only when saving/using AI keys) and an `opentick generate-key` CLI helper.
