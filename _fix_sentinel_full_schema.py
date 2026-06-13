import asyncio, asyncpg

DDL = """
DROP TABLE IF EXISTS sentinel.escalation_task CASCADE;
DROP TABLE IF EXISTS sentinel.escalation_action CASCADE;

CREATE TABLE IF NOT EXISTS sentinel.sentinel_transaction (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    status INTEGER DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS sentinel.external_observation (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    observation_type INTEGER DEFAULT 0,
    source TEXT,
    status INTEGER DEFAULT 0,
    transaction_id UUID REFERENCES sentinel.sentinel_transaction(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sentinel.expected_evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    evidence_type INTEGER DEFAULT 0,
    status INTEGER DEFAULT 0,
    transaction_id UUID REFERENCES sentinel.sentinel_transaction(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sentinel.incident_pack (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT,
    severity INTEGER DEFAULT 0,
    status INTEGER DEFAULT 0,
    transaction_id UUID REFERENCES sentinel.sentinel_transaction(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sentinel.escalation_task (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id),
    task_type INTEGER NOT NULL DEFAULT 0,
    status INTEGER NOT NULL DEFAULT 0,
    severity INTEGER NOT NULL DEFAULT 0,
    escalation_tier INTEGER NOT NULL DEFAULT 0,
    description VARCHAR(2000) NOT NULL DEFAULT '',
    due_by_utc TIMESTAMPTZ,
    assigned_to VARCHAR(255),
    target_entity VARCHAR(255),
    target_contact_email VARCHAR(255),
    trigger_evidence_id UUID REFERENCES sentinel.external_observation(id),
    trigger_expected_evidence_id UUID REFERENCES sentinel.expected_evidence(id),
    incident_pack_id UUID REFERENCES sentinel.incident_pack(id),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    completion_notes VARCHAR(2000),
    failure_reason VARCHAR(1000),
    retry_count INTEGER NOT NULL DEFAULT 0,
    max_retries INTEGER NOT NULL DEFAULT 3,
    requires_approval BOOLEAN NOT NULL DEFAULT FALSE,
    approved_by VARCHAR(255),
    approved_at TIMESTAMPTZ,
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    metadata_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS IX_escalation_task_created_at ON sentinel.escalation_task(created_at);
CREATE INDEX IF NOT EXISTS IX_escalation_task_due_by_utc ON sentinel.escalation_task(due_by_utc);
CREATE INDEX IF NOT EXISTS IX_escalation_task_severity ON sentinel.escalation_task(severity);
CREATE INDEX IF NOT EXISTS IX_escalation_task_incident_pack_id ON sentinel.escalation_task(incident_pack_id);

CREATE TABLE IF NOT EXISTS sentinel.escalation_action (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    escalation_task_id UUID REFERENCES sentinel.escalation_task(id),
    action_type INTEGER DEFAULT 0,
    status INTEGER DEFAULT 0,
    description TEXT,
    performed_by VARCHAR(255),
    performed_at TIMESTAMPTZ DEFAULT NOW(),
    metadata_json JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
"""

async def main():
    conn = await asyncpg.connect(
        host='korenetprog.postgres.database.azure.com', port=5432,
        user='bryanadmin', password='S!exy!@#12345',
        database='korenet_fabric', ssl='require'
    )
    await conn.execute("CREATE SCHEMA IF NOT EXISTS sentinel")
    await conn.execute(DDL)
    # Verify
    tables = await conn.fetch(
        "SELECT tablename FROM pg_tables WHERE schemaname='sentinel' ORDER BY tablename"
    )
    print(f"Sentinel schema tables: {[t['tablename'] for t in tables]}")
    await conn.close()

asyncio.run(main())
