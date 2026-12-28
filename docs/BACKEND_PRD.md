# OpenTick Backend PRD — Agent Spec (v3: Option 2 + Option 3 Seams)

> **Stack:** Python 3.14 · SQLAlchemy 2.1 (`psycopg` 3) · PostgreSQL 18  
> **Tenancy:** Option 2 (Household / Invite-Only Self-Hosted, no public sign-up)  
> **Active Scope:** Habits Engine (private-by-default), Eisenhower Matrix (STORED quadrant), Composite Same-Household FKs, Google Calendar Two-Way Bridge, Skylight Adapter (pyskylight), TickTick CSV Importer, Sync Outbox Worker (SKIP LOCKED)

## 01. Auth & Household DDL (PG 18)
```sql
-- PostgreSQL 18: Option 2 Auth & Household Tenancy Foundation
CREATE TABLE households (
  id         UUID PRIMARY KEY DEFAULT uuidv7(),
  name       TEXT NOT NULL,
  timezone   TEXT NOT NULL DEFAULT 'Europe/London',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE users (
  id            UUID PRIMARY KEY DEFAULT uuidv7(),
  email         TEXT UNIQUE NOT NULL,
  password_hash TEXT NULL,            -- Argon2id; nullable for future OIDC/passkeys
  display_name  TEXT NOT NULL,
  is_active     BOOLEAN NOT NULL DEFAULT true,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE household_members (
  household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  role         TEXT NOT NULL DEFAULT 'member' CHECK (role IN ('owner', 'member')),
  joined_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (household_id, user_id)
);

-- Opaque bearer tokens stored SHA-256 hashed (Capacitor-friendly)
CREATE TABLE sessions (
  id           UUID PRIMARY KEY DEFAULT uuidv7(),
  token_hash   BYTEA UNIQUE NOT NULL, -- SHA-256(raw_token)
  user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  expires_at   TIMESTAMPTZ NOT NULL,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

## 02. Domain DDL (PG 18)
```sql
-- PostgreSQL 18: Core Domain (immutable STORED vs VIRTUAL examples!)
CREATE TABLE lists (
  id           UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  owner_id     UUID NOT NULL REFERENCES users(id),
  visibility   TEXT NOT NULL DEFAULT 'household' CHECK (visibility IN ('private', 'household')),
  name         TEXT NOT NULL,
  colour       TEXT NULL,
  UNIQUE (household_id, name),
  UNIQUE (household_id, id)           -- enables composite same-household FKs
);

CREATE TABLE tasks (
  id                  UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id        UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  owner_id            UUID NOT NULL REFERENCES users(id),
  assignee_id         UUID NULL REFERENCES users(id) ON DELETE SET NULL,
  list_id             UUID NULL,
  visibility          TEXT NOT NULL DEFAULT 'household' CHECK (visibility IN ('private', 'household')),
  title               TEXT NOT NULL,
  notes               TEXT NOT NULL DEFAULT '',
  urgency             SMALLINT NOT NULL DEFAULT 0 CHECK (urgency IN (0, 1)),
  importance          SMALLINT NOT NULL DEFAULT 0 CHECK (importance IN (0, 1)),
  status              TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done', 'archived')),
  due_date            DATE NULL,
  payload_hash        TEXT NOT NULL DEFAULT '',

  -- Explicit STORED: indexed for Eisenhower Matrix queries
  eisenhower_quadrant TEXT GENERATED ALWAYS AS (
    CASE
      WHEN urgency = 1 AND importance = 1 THEN 'Q1'
      WHEN urgency = 0 AND importance = 1 THEN 'Q2'
      WHEN urgency = 1 AND importance = 0 THEN 'Q3'
      ELSE 'Q4'
    END
  ) STORED,

  -- Explicit VIRTUAL (immutable! NO now()/CURRENT_DATE): zero storage, unindexed
  priority_score      INT GENERATED ALWAYS AS (urgency::int * 2 + importance::int) VIRTUAL,
  is_actionable       BOOLEAN GENERATED ALWAYS AS (status <> 'done' AND due_date IS NOT NULL) VIRTUAL,

  updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (household_id, id),
  FOREIGN KEY (household_id, list_id) REFERENCES lists(household_id, id) ON DELETE SET NULL
);

CREATE INDEX idx_tasks_hh_vis  ON tasks (household_id, visibility, owner_id);
CREATE INDEX idx_tasks_matrix  ON tasks (household_id, eisenhower_quadrant) WHERE status = 'open';

CREATE TABLE tags (
  id           UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  name         TEXT NOT NULL,
  UNIQUE (household_id, name),
  UNIQUE (household_id, id)
);

CREATE TABLE task_tags (
  household_id UUID NOT NULL,
  task_id      UUID NOT NULL,
  tag_id       UUID NOT NULL,
  PRIMARY KEY (household_id, task_id, tag_id),
  FOREIGN KEY (household_id, task_id) REFERENCES tasks(household_id, id) ON DELETE CASCADE,
  FOREIGN KEY (household_id, tag_id)  REFERENCES tags(household_id, id)  ON DELETE CASCADE
);

CREATE TABLE habits (
  id               UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id     UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  owner_id         UUID NOT NULL REFERENCES users(id),
  visibility       TEXT NOT NULL DEFAULT 'private' CHECK (visibility IN ('private', 'household')),
  name             TEXT NOT NULL,
  kind             TEXT NOT NULL DEFAULT 'positive' CHECK (kind IN ('positive', 'avoid')),
  target_type      TEXT NOT NULL DEFAULT 'boolean'  CHECK (target_type IN ('boolean', 'numeric')),
  target_value     NUMERIC NULL,
  frequency_config JSONB NOT NULL DEFAULT '{"type":"daily"}'::jsonb,
  UNIQUE (household_id, id)
);

CREATE TABLE habit_logs (
  id           UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id UUID NOT NULL,
  habit_id     UUID NOT NULL,
  log_date     DATE NOT NULL,
  value        NUMERIC NOT NULL DEFAULT 1,
  status       TEXT NOT NULL CHECK (status IN ('done', 'skipped', 'missed')),
  UNIQUE (household_id, habit_id, log_date),
  FOREIGN KEY (household_id, habit_id) REFERENCES habits(household_id, id) ON DELETE CASCADE
);
```

## 03. Sync & Integrations DDL (PG 18)
```sql
-- PostgreSQL 18: Integrations as Rows (NOT .env singletons!)
CREATE TABLE integration_connections (
  id           UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  provider     TEXT NOT NULL CHECK (provider IN ('skylight', 'google_calendar')),
  secret_ref   TEXT NOT NULL,  -- env key name in Option 2; KMS/Vault ref in Option 3
  config_json  JSONB NOT NULL DEFAULT '{}'::jsonb, -- e.g. {"frame_id":"...","user_category_map":{}}
  enabled      BOOLEAN NOT NULL DEFAULT true,
  auth_state   TEXT NOT NULL DEFAULT 'ok' CHECK (auth_state IN ('ok', 'needs_reauth', 'disabled')),
  UNIQUE (household_id, provider),
  UNIQUE (household_id, id)
);

CREATE TABLE external_links (
  id            UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id  UUID NOT NULL,
  connection_id UUID NOT NULL,
  provider      TEXT NOT NULL,
  local_task_id UUID NOT NULL,
  remote_id     TEXT NOT NULL,
  last_hash     TEXT NOT NULL DEFAULT '',
  last_synced   TIMESTAMPTZ NULL,
  UNIQUE (household_id, provider, remote_id),
  UNIQUE (household_id, connection_id, local_task_id),
  FOREIGN KEY (household_id, connection_id) REFERENCES integration_connections(household_id, id) ON DELETE CASCADE,
  FOREIGN KEY (household_id, local_task_id) REFERENCES tasks(household_id, id) ON DELETE CASCADE
);

CREATE TABLE sync_outbox (
  id              UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id    UUID NOT NULL,
  connection_id   UUID NOT NULL,
  entity_id       UUID NOT NULL,
  op              TEXT NOT NULL CHECK (op IN ('upsert', 'complete', 'delete')),
  payload_hash    TEXT NOT NULL,
  payload_json    JSONB NOT NULL DEFAULT '{}'::jsonb,
  attempts        INT NOT NULL DEFAULT 0,
  next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  locked_at       TIMESTAMPTZ NULL,
  FOREIGN KEY (household_id, connection_id) REFERENCES integration_connections(household_id, id) ON DELETE CASCADE
);

CREATE INDEX idx_sync_outbox_pending
  ON sync_outbox (next_attempt_at)
  WHERE locked_at IS NULL;
```

## 04. Docker Compose (`postgres:18`)
```yaml
services:
  db:
    image: postgres:18
    restart: unless-stopped
    shm_size: 256mb
    environment:
      POSTGRES_USER: opentick
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-opentick}
      POSTGRES_DB: opentick
      POSTGRES_INITDB_ARGS: "--auth-host=scram-sha-256"
    # CRITICAL PG 18: Mount at /var/lib/postgresql (PGDATA=/var/lib/postgresql/18/docker)
    volumes:
      - pgdata:/var/lib/postgresql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U opentick -d opentick"]
      interval: 10s
      timeout: 5s
      retries: 5

  api:
    image: python:3.14-slim
    command: uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
    env_file: .env
    ports: ["8000:8000"]
    depends_on: { db: { condition: service_healthy } }

  # Single replica ONLY for Skylight token file safety
  sync-worker:
    image: python:3.14-slim
    command: uv run python -m app.worker
    env_file: .env
    deploy: { replicas: 1 }
    depends_on: { db: { condition: service_healthy } }

volumes:
  pgdata:
```

## 05. .env.example
```dotenv
# Option 2: Household Self-Hosted (NO public sign-up)
ALLOW_PUBLIC_SIGNUP=false
ENABLE_MULTI_HOUSEHOLD_ADMIN=false

# Python 3.14 / SQLAlchemy 2.1 / psycopg 3 / PostgreSQL 18
DATABASE_URL=postgresql+psycopg://opentick:opentick@db:5432/opentick
POSTGRES_PASSWORD=opentick
CORS_ORIGINS=http://localhost:5173,https://localhost,capacitor://localhost

# Google Calendar Two-Way Bridge
GCAL_CLIENT_ID=
GCAL_CLIENT_SECRET=

# Referenced by integration_connections.secret_ref
SKYLIGHT_HOME_SECRET=email@example.com:password
```

## 06. REST API Contract
| Method | Path / CLI | Group | Visibility | Notes |
| :--- | :--- | :--- | :--- | :--- |
| `CLI` | `opentick create-household` | Auth & CLI | Local CLI | Seeds household row (1 in v1) |
| `CLI` | `opentick create-user` | Auth & CLI | Local CLI | Argon2id hash; links household_members |
| `CLI` | `opentick seed-integration` | Auth & CLI | Local CLI | Creates integration_connections row |
| `OFF` | `POST /auth/register` | Auth & CLI | NOT MOUNTED | Disabled by ALLOW_PUBLIC_SIGNUP=false |
| `POST` | `/auth/login` | Auth & CLI | Public | Returns opaque bearer token (SHA-256 stored) |
| `POST` | `/auth/logout` | Auth & CLI | Bearer | Deletes active session row |
| `GET` | `/auth/me` | Auth & CLI | Bearer | Returns user + active household & role |
| `GET` | `/household/members` | Household | household_id | Lists members for chore assignment |
| `GET` | `/lists` | Lists & Tags | vis OR owner | Household-scoped lists |
| `POST` | `/lists` | Lists & Tags | household_id | UNIQUE (household_id, name) |
| `GET` | `/tags` | Lists & Tags | household_id | Household-scoped tags |
| `POST` | `/tags` | Lists & Tags | household_id | UNIQUE (household_id, name) |
| `GET` | `/tasks` | Tasks & Matrix | vis OR owner | Filter by list_id, status, due_date |
| `POST` | `/tasks` | Tasks & Matrix | household_id | Default visibility="household" |
| `PATCH` | `/tasks/{id}` | Tasks & Matrix | vis OR owner | RETURNING OLD/NEW → outbox on hash diff |
| `DELETE` | `/tasks/{id}` | Tasks & Matrix | owner OR hh | Enqueues delete op to sync_outbox |
| `GET` | `/matrix` | Tasks & Matrix | vis OR owner | Queries indexed STORED eisenhower_quadrant |
| `GET` | `/habits` | Habits | vis OR owner | Private habits hidden from spouse |
| `POST` | `/habits` | Habits | household_id | Default visibility="private" |
| `PATCH` | `/habits/{id}` | Habits | owner only | Update target/schedule |
| `DELETE` | `/habits/{id}` | Habits | owner only | Archive or delete habit |
| `POST` | `/habits/{id}/logs` | Habits | owner only | Upsert daily log (done|skipped|missed) |
| `GET` | `/habits/{id}/stats` | Habits | owner only | Streaks & calendar heatmap JSON |
| `POST` | `/imports/ticktick-csv` | Integrations & Sync | household_id | ?dry_run=true preview; idempotent import |
| `GET` | `/integrations` | Integrations & Sync | household_id | Returns auth_state (never raw secrets) |
| `PATCH` | `/integrations/{id}` | Integrations & Sync | role=owner | Update enabled / config_json mapping |
| `POST` | `/integrations/{id}/sync` | Integrations & Sync | household_id | 202 Accepted — nudge outbox worker |
| `GET` | `/healthz` | Integrations & Sync | Public | Liveness probe (no DB check) |
| `GET` | `/readyz` | Integrations & Sync | Public | Readiness probe (checks PG 18) |

## 07. Acceptance Criteria
### Option 2 Privacy & Isolation
- [ ] Spouse B receives 404/empty when requesting Spouse A's visibility="private" habit or task.
- [ ] Both Spouse A and Spouse B see visibility="household" chores and shared lists.
- [ ] POST /auth/register returns 404 (router is not mounted when ALLOW_PUBLIC_SIGNUP=false).
- [ ] X-Household-Id header for a non-member household is rejected with HTTP 403.

### PostgreSQL 18 Schema & Docker
- [ ] All unique constraints are household-scoped (verified by creating identical list names in two test households).
- [ ] VIRTUAL generated columns use immutable expressions only (zero now()/CURRENT_DATE).
- [ ] postgres:18 volume mounted at /var/lib/postgresql survives docker compose down && up with data intact.
- [ ] RETURNING WITH (OLD AS before, NEW AS after) updates task and enqueues outbox in 1 DB round-trip.

### Sync Adapters & Contract Suite
- [ ] SKYLIGHT_ENABLED=false resolves NullBoardAdapter with zero errors.
- [ ] BoardAuthError (401/403) trips auth_state="needs_reauth" circuit breaker without retry storms.
- [ ] Offline pytest contract suite passes with zero external network calls.

## 08. Coding-Agent Starter Prompt
```text
Read BACKEND_PRD.md and implement OpenTick Backend v3 (Option 2: Household Self-Hosted + 5 Option 3 Seams).

Stack (do NOT downgrade):
- Python 3.14 standard build (NOT 3.14t; omit from __future__ import annotations; Pydantic v2 only)
- FastAPI + SQLAlchemy 2.1 (explicit psycopg 3: postgresql+psycopg://...)
- PostgreSQL 18 (postgres:18, volume at /var/lib/postgresql, uuidv7(), scram-sha-256)

Option 2 Tenancy & Auth Rules:
- 1 household, 2 CLI-seeded users (opentick create-household / create-user / seed-integration).
- ALLOW_PUBLIC_SIGNUP=false (DO NOT mount POST /auth/register). NO RLS, KMS, or billing in v1.
- Opaque bearer tokens stored SHA-256 hashed in sessions; Argon2id password_hash (nullable).
- Single get_ctx() -> RequestContext(user_id, household_id, role) dependency; optional X-Household-Id check.
- Active scope: Habits Engine (private-by-default), Eisenhower Matrix (STORED quadrant), Composite Same-Household FKs, Google Calendar Two-Way Bridge, Skylight Adapter (pyskylight), TickTick CSV Importer, Sync Outbox Worker (SKIP LOCKED).

Execution: Work phase by phase (Phase 1 -> 5). Run ruff, mypy, and offline pytest after each phase and stop for review.
```
