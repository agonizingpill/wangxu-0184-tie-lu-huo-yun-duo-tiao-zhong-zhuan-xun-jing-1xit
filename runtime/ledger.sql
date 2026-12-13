CREATE TABLE IF NOT EXISTS revisions (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    entity TEXT NOT NULL,
    ref TEXT NOT NULL,
    rev INTEGER NOT NULL CHECK(rev > 0),
    actor TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    operation TEXT NOT NULL,
    snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(entity, ref, rev)
);
CREATE INDEX IF NOT EXISTS commits_idx ON revisions(operation_id);
CREATE INDEX IF NOT EXISTS by_operation ON revisions(operation, seq);
CREATE TABLE IF NOT EXISTS sys_receipts (
    actor TEXT NOT NULL,
    request_id TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    outcome TEXT NOT NULL,
    PRIMARY KEY(actor, request_id)
);
CREATE TABLE IF NOT EXISTS counters (
    entity TEXT PRIMARY KEY,
    inserts INTEGER NOT NULL,
    updates INTEGER NOT NULL,
    watermark INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS maintenance (
    job TEXT PRIMARY KEY,
    watermark INTEGER NOT NULL,
    detail TEXT NOT NULL,
    heartbeat REAL NOT NULL
);
