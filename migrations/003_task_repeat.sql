-- PostgreSQL 18: Repeating tasks support

ALTER TABLE tasks
  ADD COLUMN IF NOT EXISTS repeat_rule JSONB NULL;
