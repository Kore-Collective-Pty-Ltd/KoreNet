"""Apply the full Sentinel EF Core schema to the postgres database (where sentinel connects)."""
import asyncio, asyncpg

DDL = """
-- Drop existing tables in correct dependency order
DROP TABLE IF EXISTS sentinel.escalation_action CASCADE;
DROP TABLE IF EXISTS sentinel.escalation_task CASCADE;
DROP TABLE IF EXISTS sentinel.sentinel_event CASCADE;
DROP TABLE IF EXISTS sentinel.transaction_state_transition CASCADE;
DROP TABLE IF EXISTS sentinel.expected_evidence CASCADE;
DROP TABLE IF EXISTS sentinel.external_observation CASCADE;
DROP TABLE IF EXISTS sentinel.incident_pack CASCADE;
DROP TABLE IF EXISTS sentinel_internal.divergence_record CASCADE;
DROP TABLE IF EXISTS sentinel_internal.pattern_tracker CASCADE;
DROP TABLE IF EXISTS sentinel.sentinel_transaction CASCADE;

CREATE SCHEMA IF NOT EXISTS sentinel;
CREATE SCHEMA IF NOT EXISTS sentinel_internal;

-- sentinel_internal.pattern_tracker
CREATE TABLE sentinel_internal.pattern_tracker (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rail_type INTEGER NOT NULL DEFAULT 0,
    counterparty VARCHAR(255) NOT NULL DEFAULT '',
    amount_band VARCHAR(50) NOT NULL DEFAULT '',
    pattern_type VARCHAR(100) NOT NULL DEFAULT '',
    occurrence_count BIGINT NOT NULL DEFAULT 0,
    occurrences_24h INTEGER NOT NULL DEFAULT 0,
    occurrences_7d INTEGER NOT NULL DEFAULT 0,
    occurrences_30d INTEGER NOT NULL DEFAULT 0,
    avg_delay_seconds DOUBLE PRECISION,
    max_delay_seconds BIGINT,
    min_delay_seconds BIGINT,
    stddev_delay_seconds DOUBLE PRECISION,
    delay_frequency DOUBLE PRECISION,
    first_occurrence_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_occurrence_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    is_flagged BOOLEAN NOT NULL DEFAULT FALSE,
    flag_reason VARCHAR(500),
    flagged_at TIMESTAMPTZ,
    flag_threshold DOUBLE PRECISION,
    sample_transaction_ids_json JSONB,
    trend_direction INTEGER NOT NULL DEFAULT 0,
    trend_percentage_7d DOUBLE PRECISION,
    statistics_json JSONB,
    metadata_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

-- sentinel.sentinel_transaction
CREATE TABLE sentinel.sentinel_transaction (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    kore_id VARCHAR(100) NOT NULL DEFAULT '',
    amount NUMERIC(20,4) NOT NULL DEFAULT 0,
    currency VARCHAR(3) NOT NULL DEFAULT 'ZAR',
    rail_type INTEGER NOT NULL DEFAULT 0,
    direction INTEGER NOT NULL DEFAULT 0,
    external_primary_reference VARCHAR(255),
    uetr UUID,
    bank_reference VARCHAR(100),
    provider_reference VARCHAR(100),
    current_state INTEGER NOT NULL DEFAULT 0,
    state_version INTEGER NOT NULL DEFAULT 0,
    source_vault_id VARCHAR(100),
    target_vault_id VARCHAR(100),
    sender_institution VARCHAR(255),
    sender_bic VARCHAR(11),
    receiver_institution VARCHAR(255),
    receiver_bic VARCHAR(11),
    beneficiary_name VARCHAR(255),
    beneficiary_account VARCHAR(100),
    originator_name VARCHAR(255),
    originator_account VARCHAR(100),
    counterparty VARCHAR(255),
    value_date TIMESTAMPTZ,
    remittance_info VARCHAR(1000),
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    escalation_tier INTEGER NOT NULL DEFAULT 0,
    is_frozen BOOLEAN NOT NULL DEFAULT FALSE,
    freeze_reason VARCHAR(500),
    frozen_at TIMESTAMPTZ,
    metadata_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ,
    row_version BYTEA
);

-- sentinel_internal.divergence_record
CREATE TABLE sentinel_internal.divergence_record (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id) ON DELETE CASCADE,
    kore_id VARCHAR(100) NOT NULL DEFAULT '',
    intended_state INTEGER NOT NULL DEFAULT 0,
    observed_state INTEGER NOT NULL DEFAULT 0,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    duration_seconds BIGINT,
    resolved_at TIMESTAMPTZ,
    is_active BOOLEAN NOT NULL DEFAULT FALSE,
    rail_type INTEGER NOT NULL DEFAULT 0,
    counterparty VARCHAR(255),
    amount_band VARCHAR(50),
    amount NUMERIC(20,4),
    currency VARCHAR(3),
    root_cause VARCHAR(1000),
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    metadata_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

-- sentinel.external_observation
CREATE TABLE sentinel.external_observation (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id) ON DELETE CASCADE,
    observation_type INTEGER NOT NULL DEFAULT 0,
    source VARCHAR(255) NOT NULL DEFAULT '',
    raw_payload_json JSONB,
    matched_state INTEGER,
    confidence DOUBLE PRECISION,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    metadata_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- sentinel.expected_evidence
CREATE TABLE sentinel.expected_evidence (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id) ON DELETE CASCADE,
    expected_state INTEGER NOT NULL DEFAULT 0,
    evidence_type INTEGER NOT NULL DEFAULT 0,
    source VARCHAR(255) NOT NULL DEFAULT '',
    is_received BOOLEAN NOT NULL DEFAULT FALSE,
    is_overdue BOOLEAN NOT NULL DEFAULT FALSE,
    expected_by_utc TIMESTAMPTZ,
    received_at TIMESTAMPTZ,
    matched_observation_id UUID,
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    metadata_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- sentinel.incident_pack
CREATE TABLE sentinel.incident_pack (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id) ON DELETE CASCADE,
    title VARCHAR(500) NOT NULL DEFAULT '',
    severity INTEGER NOT NULL DEFAULT 0,
    status INTEGER NOT NULL DEFAULT 0,
    description VARCHAR(2000),
    root_cause VARCHAR(1000),
    impact_assessment VARCHAR(1000),
    remediation_steps VARCHAR(2000),
    assigned_to VARCHAR(255),
    opened_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    closed_at TIMESTAMPTZ,
    sla_breach_at TIMESTAMPTZ,
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    metadata_json JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ
);

-- sentinel.escalation_task
CREATE TABLE sentinel.escalation_task (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id) ON DELETE CASCADE,
    task_type INTEGER NOT NULL DEFAULT 0,
    status INTEGER NOT NULL DEFAULT 0,
    severity INTEGER NOT NULL DEFAULT 0,
    escalation_tier INTEGER NOT NULL DEFAULT 0,
    description VARCHAR(2000) NOT NULL DEFAULT '',
    due_by_utc TIMESTAMPTZ,
    assigned_to VARCHAR(255),
    target_entity VARCHAR(255),
    target_contact_email VARCHAR(255),
    trigger_evidence_id UUID REFERENCES sentinel.external_observation(id) ON DELETE RESTRICT,
    trigger_expected_evidence_id UUID REFERENCES sentinel.expected_evidence(id) ON DELETE RESTRICT,
    incident_pack_id UUID REFERENCES sentinel.incident_pack(id) ON DELETE RESTRICT,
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

-- sentinel.sentinel_event
CREATE TABLE sentinel.sentinel_event (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id) ON DELETE CASCADE,
    event_type INTEGER NOT NULL DEFAULT 0,
    severity INTEGER NOT NULL DEFAULT 0,
    source VARCHAR(255),
    description VARCHAR(2000),
    payload_json JSONB,
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- sentinel.transaction_state_transition
CREATE TABLE sentinel.transaction_state_transition (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID NOT NULL REFERENCES sentinel.sentinel_transaction(id) ON DELETE CASCADE,
    from_state INTEGER NOT NULL DEFAULT 0,
    to_state INTEGER NOT NULL DEFAULT 0,
    trigger_type INTEGER NOT NULL DEFAULT 0,
    trigger_evidence_id UUID REFERENCES sentinel.external_observation(id),
    reason VARCHAR(500),
    actor VARCHAR(255),
    correlation_id UUID NOT NULL DEFAULT gen_random_uuid(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- sentinel.escalation_action
CREATE TABLE sentinel.escalation_action (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    escalation_task_id UUID REFERENCES sentinel.escalation_task(id) ON DELETE CASCADE,
    action_type INTEGER NOT NULL DEFAULT 0,
    status INTEGER NOT NULL DEFAULT 0,
    description TEXT,
    performed_by VARCHAR(255),
    performed_at TIMESTAMPTZ DEFAULT NOW(),
    result_json JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Indexes
CREATE INDEX IF NOT EXISTS IX_pattern_tracker_counterparty ON sentinel_internal.pattern_tracker(counterparty);
CREATE INDEX IF NOT EXISTS IX_pattern_tracker_is_flagged ON sentinel_internal.pattern_tracker(is_flagged);
CREATE INDEX IF NOT EXISTS IX_sentinel_tx_kore_id ON sentinel.sentinel_transaction(kore_id);
CREATE INDEX IF NOT EXISTS IX_sentinel_tx_created ON sentinel.sentinel_transaction(created_at);
CREATE INDEX IF NOT EXISTS IX_sentinel_tx_state ON sentinel.sentinel_transaction(current_state);
CREATE INDEX IF NOT EXISTS IX_divergence_tx ON sentinel_internal.divergence_record(transaction_id);
CREATE INDEX IF NOT EXISTS IX_divergence_active ON sentinel_internal.divergence_record(is_active);
CREATE INDEX IF NOT EXISTS IX_ext_obs_tx ON sentinel.external_observation(transaction_id);
CREATE INDEX IF NOT EXISTS IX_exp_ev_tx ON sentinel.expected_evidence(transaction_id);
CREATE INDEX IF NOT EXISTS IX_inc_pack_tx ON sentinel.incident_pack(transaction_id);
CREATE INDEX IF NOT EXISTS IX_esc_task_tx ON sentinel.escalation_task(transaction_id);
CREATE INDEX IF NOT EXISTS IX_esc_task_status ON sentinel.escalation_task(status);
CREATE INDEX IF NOT EXISTS IX_esc_task_severity ON sentinel.escalation_task(severity);
CREATE INDEX IF NOT EXISTS IX_esc_task_due ON sentinel.escalation_task(due_by_utc);
CREATE INDEX IF NOT EXISTS IX_event_tx ON sentinel.sentinel_event(transaction_id);
CREATE INDEX IF NOT EXISTS IX_transition_tx ON sentinel.transaction_state_transition(transaction_id);

-- Permissions
GRANT USAGE ON SCHEMA sentinel TO PUBLIC;
GRANT USAGE ON SCHEMA sentinel_internal TO PUBLIC;
GRANT ALL ON ALL TABLES IN SCHEMA sentinel TO PUBLIC;
GRANT ALL ON ALL TABLES IN SCHEMA sentinel_internal TO PUBLIC;
GRANT ALL ON ALL SEQUENCES IN SCHEMA sentinel TO PUBLIC;
GRANT ALL ON ALL SEQUENCES IN SCHEMA sentinel_internal TO PUBLIC;
"""

async def main():
    conn = await asyncpg.connect(
        host='korenetprog.postgres.database.azure.com', port=5432,
        user='bryanadmin', password='S!exy!@#12345',
        database='postgres', ssl='require'
    )
    await conn.execute(DDL)

    # Verify
    for schema in ['sentinel', 'sentinel_internal']:
        rows = await conn.fetch(
            f"SELECT tablename FROM pg_tables WHERE schemaname='{schema}' ORDER BY tablename"
        )
        print(f"{schema}: {[r['tablename'] for r in rows]}")

    # Test the exact query path
    await conn.fetch("SELECT * FROM sentinel.escalation_task LIMIT 1")
    await conn.fetch("SELECT * FROM sentinel_internal.pattern_tracker LIMIT 1")
    print("ALL OK — sentinel schema fully applied to postgres DB")
    await conn.close()

asyncio.run(main())
