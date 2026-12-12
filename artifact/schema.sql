-- Schema for the two anonymized Nsight Systems rows and the measured
-- rank-step summaries carried in the native-extract artifact.

CREATE TABLE IF NOT EXISTS events (
    rank           TEXT NOT NULL,
    global_pid     TEXT NOT NULL,
    context_id     INTEGER NOT NULL,
    event_id       INTEGER NOT NULL,
    event_sync_id  INTEGER NOT NULL,
    stream_id      INTEGER NOT NULL,
    kind           TEXT NOT NULL CHECK (kind IN ('record', 'wait')),
    api            INTEGER,
    start          REAL,
    end            REAL,
    device         INTEGER,
    threads        INTEGER
);

CREATE TABLE IF NOT EXISTS collectives (
    rank          TEXT NOT NULL,
    communicator  TEXT NOT NULL,
    step          INTEGER NOT NULL,
    sequence      INTEGER NOT NULL,
    bytes         INTEGER NOT NULL,
    channels      INTEGER NOT NULL
);
