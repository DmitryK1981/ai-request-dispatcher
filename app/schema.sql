PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    external_id TEXT,
    source TEXT NOT NULL,
    category TEXT NOT NULL,
    summary TEXT NOT NULL,
    original_summary TEXT NOT NULL,
    priority TEXT NOT NULL,
    next_action TEXT NOT NULL,
    fields_json TEXT NOT NULL,
    confidence TEXT NOT NULL,
    escalate INTEGER NOT NULL,
    escalation_reason TEXT,
    missing_fields_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS manager_tasks (
    id TEXT PRIMARY KEY,
    ticket_id TEXT NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    priority TEXT NOT NULL,
    assigned_to TEXT NOT NULL DEFAULT 'manager',
    status TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL,
    updated_at TEXT,
    closed_at TEXT,
    closed_by TEXT
);

CREATE TABLE IF NOT EXISTS task_events (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL REFERENCES manager_tasks(id) ON DELETE CASCADE,
    action TEXT NOT NULL,
    actor TEXT NOT NULL,
    note TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS webhook_outbox (
    id TEXT PRIMARY KEY,
    event_id TEXT NOT NULL UNIQUE,
    event_type TEXT NOT NULL,
    ticket_id TEXT NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    payload_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    created_at TEXT NOT NULL,
    sent_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    id TEXT PRIMARY KEY,
    request_id TEXT NOT NULL,
    received_at TEXT NOT NULL,
    source TEXT,
    raw_text TEXT NOT NULL,
    status TEXT NOT NULL,
    model TEXT,
    prompt_version TEXT,
    as_of_date TEXT,
    response_format TEXT,
    temperature_sent REAL,
    reasoning_effort TEXT,
    stop_reason TEXT,
    raw_output TEXT,
    parsed_result_json TEXT,
    final_result_json TEXT,
    reason_code TEXT,
    error TEXT,
    latency_ms INTEGER,
    input_tokens INTEGER,
    output_tokens INTEGER,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_tickets_status_created
    ON tickets(status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_tickets_category
    ON tickets(category);
CREATE INDEX IF NOT EXISTS idx_audit_request
    ON audit_log(request_id);
CREATE INDEX IF NOT EXISTS idx_task_events_task
    ON task_events(task_id, created_at ASC);
CREATE INDEX IF NOT EXISTS idx_webhook_status_created
    ON webhook_outbox(status, created_at ASC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_tickets_external
    ON tickets(source, external_id)
    WHERE external_id IS NOT NULL;
