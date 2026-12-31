CREATE TABLE IF NOT EXISTS time_trackers (
    id UUID PRIMARY KEY DEFAULT uuidv7(),
    household_id UUID NOT NULL REFERENCES households(id) ON DELETE CASCADE,
    owner_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    visibility TEXT NOT NULL DEFAULT 'private' CHECK (visibility IN ('private', 'household')),
    name TEXT NOT NULL,
    colour TEXT NULL,
    unit TEXT NOT NULL DEFAULT 'h',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (household_id, id)
);

CREATE TABLE IF NOT EXISTS time_entries (
    id UUID PRIMARY KEY DEFAULT uuidv7(),
    household_id UUID NOT NULL,
    tracker_id UUID NOT NULL,
    entry_date DATE NOT NULL,
    hours NUMERIC NOT NULL CHECK (hours >= 0),
    note TEXT NOT NULL DEFAULT '',
    UNIQUE (household_id, tracker_id, entry_date),
    FOREIGN KEY (household_id, tracker_id)
        REFERENCES time_trackers(household_id, id)
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_time_entries_tracker_date
    ON time_entries (tracker_id, entry_date DESC);
