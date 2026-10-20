-- RETIRED (PostgreSQL): this script is the historical PostgreSQL DDL evidence
-- for the pre-consolidation estate. KoreNetProd (Azure SQL) is authoritative;
-- the T-SQL equivalents live in the module EF migrations and
-- korenet_infrastructure/persistence/migrations. Do not execute against
-- Azure SQL -- syntax is PostgreSQL-only and preserved for provenance.
-- ---------------------------------------------------------------------

-- Sentinel Visibility Watchdog Database Migration
-- Creates tables for tracking payment visibility state and escalation events
-- PostgreSQL migration script

-- Create payment_visibility_state table
CREATE TABLE IF NOT EXISTS payment_visibility_state (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kore_id UUID NOT NULL UNIQUE,
    transfer_id VARCHAR(100),
    rail VARCHAR(20) NOT NULL,
    bank VARCHAR(50) NOT NULL,
    beneficiary_name VARCHAR(200),
    beneficiary_account VARCHAR(50),
    amount NUMERIC(18,2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    value_date DATE NOT NULL,
    settlement_status VARCHAR(30) NOT NULL DEFAULT 'INITIATED',
    visibility_status VARCHAR(20) NOT NULL DEFAULT 'UNKNOWN',
    evidence_refs JSONB,
    last_event_at TIMESTAMPTZ NOT NULL,
    first_settled_at TIMESTAMPTZ,
    first_credit_confirmed_at TIMESTAMPTZ,
    visibility_confirmed_at TIMESTAMPTZ,
    escalation_level INT NOT NULL DEFAULT 0,
    next_escalation_at TIMESTAMPTZ,
    confirmed_by VARCHAR(100),
    confirmation_channel VARCHAR(50),
    confirmation_note VARCHAR(1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Create indexes for payment_visibility_state
CREATE INDEX IF NOT EXISTS idx_pvs_transfer_id ON payment_visibility_state(transfer_id);
CREATE INDEX IF NOT EXISTS idx_pvs_rail_bank ON payment_visibility_state(rail, bank);
CREATE INDEX IF NOT EXISTS idx_pvs_settlement_status ON payment_visibility_state(settlement_status);
CREATE INDEX IF NOT EXISTS idx_pvs_visibility_status ON payment_visibility_state(visibility_status);
CREATE INDEX IF NOT EXISTS idx_pvs_next_escalation_at ON payment_visibility_state(next_escalation_at);
CREATE INDEX IF NOT EXISTS idx_pvs_first_credit_confirmed_at ON payment_visibility_state(first_credit_confirmed_at);
CREATE INDEX IF NOT EXISTS idx_pvs_created_at ON payment_visibility_state(created_at);

-- Create index for escalation query (visibility not confirmed and due for escalation)
CREATE INDEX IF NOT EXISTS idx_pvs_escalation_due 
    ON payment_visibility_state(next_escalation_at) 
    WHERE visibility_status != 'CONFIRMED' AND next_escalation_at IS NOT NULL;

-- Create escalation_event_log table
CREATE TABLE IF NOT EXISTS escalation_event_log (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    kore_id UUID NOT NULL,
    level INT NOT NULL,
    channel VARCHAR(30) NOT NULL,
    payload JSONB,
    sent_at TIMESTAMPTZ NOT NULL,
    result VARCHAR(20) NOT NULL,
    error VARCHAR(2000),
    reference_id VARCHAR(200),
    duration_ms INT
);

-- Create indexes for escalation_event_log
CREATE INDEX IF NOT EXISTS idx_eel_kore_id ON escalation_event_log(kore_id);
CREATE INDEX IF NOT EXISTS idx_eel_kore_id_level ON escalation_event_log(kore_id, level);
CREATE INDEX IF NOT EXISTS idx_eel_sent_at ON escalation_event_log(sent_at);
CREATE INDEX IF NOT EXISTS idx_eel_channel ON escalation_event_log(channel);

-- Create function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create trigger for automatic updated_at
DROP TRIGGER IF EXISTS update_payment_visibility_state_updated_at ON payment_visibility_state;
CREATE TRIGGER update_payment_visibility_state_updated_at
    BEFORE UPDATE ON payment_visibility_state
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Add comments for documentation
COMMENT ON TABLE payment_visibility_state IS 'Tracks payment visibility state for Sentinel Visibility Watchdog';
COMMENT ON TABLE escalation_event_log IS 'Logs escalation events for audit and debugging';

COMMENT ON COLUMN payment_visibility_state.kore_id IS 'Unique KoreNet transaction identifier';
COMMENT ON COLUMN payment_visibility_state.rail IS 'Payment rail: EFT, SWIFT, SEPA, FEDWIRE, RTP, ACH';
COMMENT ON COLUMN payment_visibility_state.settlement_status IS 'INITIATED, SUBMITTED, SETTLED, CREDIT_CONFIRMED';
COMMENT ON COLUMN payment_visibility_state.visibility_status IS 'UNKNOWN, NOT_CONFIRMED, CONFIRMED';
COMMENT ON COLUMN payment_visibility_state.evidence_refs IS 'JSON: EFTConfirmationId, UETR, POPId, CreditConfirmationId, AckRefs';
COMMENT ON COLUMN payment_visibility_state.escalation_level IS '0=none, 1-4=escalation ladder levels';
COMMENT ON COLUMN payment_visibility_state.next_escalation_at IS 'When next escalation should fire';

COMMENT ON COLUMN escalation_event_log.channel IS 'Teams, Email, CRM, ServiceBus';
COMMENT ON COLUMN escalation_event_log.result IS 'SUCCESS, FAILED, PARTIAL';
