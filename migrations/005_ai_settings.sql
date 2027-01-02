CREATE TABLE IF NOT EXISTS user_ai_settings (
    id UUID PRIMARY KEY DEFAULT uuidv7(),
    household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider TEXT NOT NULL CHECK (provider IN ('gemini', 'anthropic', 'openai')),
    model TEXT NOT NULL DEFAULT '',
    api_key_encrypted BYTEA NOT NULL,
    api_key_hint TEXT NOT NULL DEFAULT '',
    share_with_household BOOLEAN NOT NULL DEFAULT false,
    enabled BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (household_id, user_id, provider)
);

CREATE INDEX IF NOT EXISTS idx_user_ai_settings_hh_provider
    ON user_ai_settings (household_id, provider);
