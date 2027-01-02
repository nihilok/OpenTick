# OpenTick

A calm, self-hosted household task, habit, calendar, Eisenhower Matrix, time tracker, and focus planner — with optional BYOK AI voice capture, a PWA, and a bundled Android app.

## Features

- **Tasks & Lists:** Quick-add parser, recurrence (`daily`, `weekly`, `weekdays`), private vs. household visibility, due date/time sorting, and **Mine / Everyone** filtering.
- **Eisenhower Matrix:** Four-quadrant prioritization (`Q1`–`Q4`) driven by PostgreSQL generated columns.
- **Calendar:** Scheduled tasks alongside optional multi-calendar Google Calendar sync.
- **Habits:** Daily/weekly/weekday tracking, streaks, heatmaps, and multi-time reminder alerts.
- **Time Trackers:** Multiple independent trackers with daily logging, bulk fill, Excel/JSON export, and backup import.
- **Focus Timer:** Pomodoro timer with optional task and time-tracker logging.
- **AI Voice Capture (BYOK):** One-tap voice/text capture with tools to create tasks, create habits (with reminders), log time, and query today's tasks, streaks, or monthly hours. Supports **Gemini**, **Anthropic**, and **OpenAI** with Fernet-encrypted keys and optional household sharing.
- **Household Management:** Owner-only member management in Settings (public sign-up stays disabled by default), plus Skylight profile linking by name.
- **Web/PWA & Android:** Responsive web app / installable PWA and a signed, bundled Capacitor Android APK (configurable Server URL on login, native speech recognition, full-screen reminder overlays).

---

## Self-Hosting

### Requirements
- Docker & Docker Compose
- PostgreSQL 18 (included in `docker-compose.yml`)
- Optional reverse proxy with HTTPS (required for PWA installation and Web Push)

### 1. Configure `.env`
```bash
cp .env.example .env
```
Key settings:
- `DATABASE_URL` / `POSTGRES_PASSWORD` — PostgreSQL 18 connection credentials.
- `CORS_ORIGINS` — include your web origin plus `https://localhost,capacitor://localhost` so bundled Android APKs can connect.
- `ALLOW_PUBLIC_SIGNUP=false` — recommended for household self-hosting (owners add members inside the app).
- `OPENTICK_ENCRYPTION_KEY` *(optional)* — Fernet key used to encrypt BYOK AI provider keys at rest. Required only if you use AI features. Generate one with:
  ```bash
  uv run opentick generate-key
  ```
- `GCAL_CLIENT_ID` / `GCAL_CLIENT_SECRET` *(optional)* — Google Calendar & Google Tasks bridge.
- `MS_TODO_CLIENT_ID` / `MS_TODO_CLIENT_SECRET` / `MS_TODO_TENANT` *(optional)* — Microsoft To Do (bridges Samsung Reminders).
- `SKYLIGHT_ENABLED` / `SKYLIGHT_HOME_SECRET` *(optional)* — Skylight Calendar two-way sync (`sync-worker` runs with `replicas: 1`).
- `OPENTICK_PUBLIC_URL` / `OPENTICK_OAUTH_CLIENT_ID` / `OPENTICK_OAUTH_CLIENT_SECRET` *(optional)* — Remote MCP / Gemini Connected Apps OAuth 2.1 connector.

For step-by-step setup of every integration, see [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md).

### 2. Start services & apply migrations
```bash
docker compose up -d --build
for f in migrations/*.sql; do
  docker compose exec -T db psql -U opentick -d opentick -v ON_ERROR_STOP=1 < "$f"
done
```

### 3. Create your first household & owner account
```bash
HH_ID=$(docker compose exec -T api uv run --no-sync opentick create-household --name "Home" --timezone "Europe/London")
docker compose exec -it api uv run --no-sync opentick create-user \
  --email "you@example.com" \
  --display-name "You" \
  --household-id "$HH_ID" \
  --role owner
```
After signing in as an owner, you can add/remove additional members from **Sync & Import → Household Members** (no CLI needed).

### 4. Build & serve the web frontend
```bash
cd web
npm ci
npm run build
```
Serve `web/dist/` as a static SPA and reverse-proxy `/api/v1/` to the `api` container (port `8000`).

### 5. Android App (optional)
Download a signed bundled APK from [GitHub Releases](https://github.com/nihilok/OpenTick/releases), enter your server URL (e.g. `https://opentick.example.com`) on login, and sign in. See [docs/PACKAGING.md](docs/PACKAGING.md) for local and release builds.

---

## Contributing

Contributions are welcome! Please read the relevant docs before making large changes:

- **Specs & PRDs:** [docs/specs/](docs/specs/)
  - [docs/specs/BACKEND_PRD.md](docs/specs/BACKEND_PRD.md) — backend architecture, schema, and API contracts
  - [docs/specs/AI_ASSISTANT_PRD.md](docs/specs/AI_ASSISTANT_PRD.md) — BYOK AI voice capture & provider abstraction
  - [docs/specs/TASK_INTEGRATIONS_PRD.md](docs/specs/TASK_INTEGRATIONS_PRD.md) — two-way Google Tasks & Microsoft To Do sync design
- **Integrations Setup:** [docs/INTEGRATIONS.md](docs/INTEGRATIONS.md)
- **Product & Design:** [PRODUCT.md](PRODUCT.md), [DESIGN.md](DESIGN.md)
- **Agent / Contributor Conventions:** [AGENTS.md](AGENTS.md)
- **Android Packaging:** [docs/PACKAGING.md](docs/PACKAGING.md)

### Local development setup
Backend (**Python 3.14**, managed with `uv`):
```bash
uv sync
uv run uvicorn app.main:app --reload
```

Frontend (**Node 24**, React 19, Vite, vanilla-extract):
```bash
cd web
npm ci
npm run dev
```

### Verification gates
Run both checks before opening a PR (tests stay 100% offline — no external network calls):

```bash
# Backend
uv run ruff check . && uv run ruff format --check . && uv run ty check app tests && uv run pytest

# Frontend
cd web && npx biome check && npm run build
```

If you change FastAPI routes or schemas, regenerate the frontend OpenAPI types:
```bash
uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))" > web/openapi.json
cd web && npm run gen:api
```

---

## License

[MIT](LICENSE)
