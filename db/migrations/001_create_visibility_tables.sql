-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Idempotent creation of KIP-CBS visibility artifacts

CREATE TABLE IF NOT EXISTS cbs_posts (
    idem VARCHAR(255) PRIMARY KEY,
    pid VARCHAR(100) NOT NULL,
    uetr VARCHAR(100) NOT NULL,
    dda VARCHAR(50) NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    currency CHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    attempts INTEGER NOT NULL DEFAULT 0,
    last_try TIMESTAMPTZ,
    response JSONB,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS visibility_events (
    event_id SERIAL PRIMARY KEY,
    type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    pid VARCHAR(100) NOT NULL,
    uetr VARCHAR(100) NOT NULL,
    ts TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_visibility_events_pid_uetr ON visibility_events(pid, uetr);
CREATE INDEX IF NOT EXISTS idx_visibility_events_type ON visibility_events(type);

CREATE TABLE IF NOT EXISTS visibility_deadletter (
    id SERIAL PRIMARY KEY,
    pid VARCHAR(100) NOT NULL,
    uetr VARCHAR(100) NOT NULL,
    reason VARCHAR(200) NOT NULL,
    details TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    resolved_at TIMESTAMPTZ,
    resolution VARCHAR(100)
);
