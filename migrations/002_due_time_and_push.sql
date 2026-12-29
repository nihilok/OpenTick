-- PostgreSQL 18: Task due_time and PWA Web Push subscriptions

ALTER TABLE tasks
  ADD COLUMN IF NOT EXISTS due_time    TIME NULL,
  ADD COLUMN IF NOT EXISTS notified_at TIMESTAMPTZ NULL;

CREATE INDEX IF NOT EXISTS idx_tasks_due_notify
  ON tasks (due_date, due_time)
  WHERE status = 'open' AND due_date IS NOT NULL AND due_time IS NOT NULL AND notified_at IS NULL;

CREATE TABLE IF NOT EXISTS push_subscriptions (
  id           UUID PRIMARY KEY DEFAULT uuidv7(),
  household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
  user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  endpoint     TEXT UNIQUE NOT NULL,
  p256dh       TEXT NOT NULL,
  auth         TEXT NOT NULL,
  user_agent   TEXT NOT NULL DEFAULT '',
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_push_subs_hh_user
  ON push_subscriptions (household_id, user_id);
