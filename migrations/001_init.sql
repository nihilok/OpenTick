-- PostgreSQL 18: OpenTick Backend v3 (Option 2 + Option 3 Seams)

-- 01. Auth & Household Tenancy Foundation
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

-- 02. Core Domain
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

-- 03. Sync & Integrations (Integrations as Rows, NOT .env singletons)
CREATE TABLE integration_connections (
  id           UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  provider     TEXT NOT NULL CHECK (provider IN ('skylight', 'google_calendar')),
  secret_ref   TEXT NOT NULL,  -- env key name in Option 2; KMS/Vault ref in Option 3
  config_json  JSONB NOT NULL DEFAULT '{}'::jsonb,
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
