-- Expand integration_connections provider allowlist for two-way task sync
ALTER TABLE integration_connections
    DROP CONSTRAINT IF EXISTS integration_connections_provider_check;

ALTER TABLE integration_connections
    DROP CONSTRAINT IF EXISTS ck_integrations_provider;

ALTER TABLE integration_connections
    ADD CONSTRAINT ck_integrations_provider
    CHECK (provider IN ('skylight', 'google_calendar', 'google_tasks', 'microsoft_todo'));
