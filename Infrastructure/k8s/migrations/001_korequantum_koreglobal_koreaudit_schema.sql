-- KoreQuantum, KoreGlobal, KoreAudit Database Schema Migration
-- Version: 7.7.7
-- Description: Creates tables for valuations, liquidity_tokens, audit_records, posts, and routes
-- Author: KoreNet Team
-- Date: 2025-12-05

-- Enable UUID extension if not already enabled
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================================
-- VALUATIONS TABLE
-- Stores valuation anchors from Beijing and other sources
-- ============================================================================
CREATE TABLE IF NOT EXISTS valuations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source VARCHAR(255) NOT NULL,
    amount NUMERIC(38, 18) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    anchor_meta JSONB DEFAULT '{}',
    valuation_type VARCHAR(50) DEFAULT 'STANDARD',
    status VARCHAR(50) DEFAULT 'PENDING',
    verified_by VARCHAR(255),
    verified_at TIMESTAMPTZ,
    signature VARCHAR(512),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_valuations_amount_positive CHECK (amount >= 0),
    CONSTRAINT chk_valuations_status CHECK (status IN ('PENDING', 'VERIFIED', 'REJECTED', 'EXPIRED', 'CONVERTED'))
);

CREATE INDEX IF NOT EXISTS idx_valuations_source ON valuations(source);
CREATE INDEX IF NOT EXISTS idx_valuations_status ON valuations(status);
CREATE INDEX IF NOT EXISTS idx_valuations_created_at ON valuations(created_at);
CREATE INDEX IF NOT EXISTS idx_valuations_currency ON valuations(currency);

-- ============================================================================
-- LIQUIDITY_TOKENS TABLE
-- Stores liquidity tokens generated from valuations
-- ============================================================================
CREATE TABLE IF NOT EXISTS liquidity_tokens (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    valuation_id UUID NOT NULL REFERENCES valuations(id) ON DELETE RESTRICT,
    token VARCHAR(255) UNIQUE NOT NULL,
    token_type VARCHAR(50) DEFAULT 'STANDARD',
    amount NUMERIC(38, 18) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    status VARCHAR(50) DEFAULT 'CREATED',
    signature VARCHAR(512),
    signed_by VARCHAR(255),
    signed_at TIMESTAMPTZ,
    expires_at TIMESTAMPTZ,
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_liquidity_tokens_amount_positive CHECK (amount >= 0),
    CONSTRAINT chk_liquidity_tokens_status CHECK (status IN ('CREATED', 'POSTABLE', 'POSTED', 'SETTLED', 'REVOKED', 'EXPIRED'))
);

CREATE INDEX IF NOT EXISTS idx_liquidity_tokens_valuation_id ON liquidity_tokens(valuation_id);
CREATE INDEX IF NOT EXISTS idx_liquidity_tokens_token ON liquidity_tokens(token);
CREATE INDEX IF NOT EXISTS idx_liquidity_tokens_status ON liquidity_tokens(status);
CREATE INDEX IF NOT EXISTS idx_liquidity_tokens_created_at ON liquidity_tokens(created_at);

-- ============================================================================
-- ROUTES TABLE
-- Stores routing configuration for koreglobal
-- ============================================================================
CREATE TABLE IF NOT EXISTS routes (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    route_name VARCHAR(255) NOT NULL UNIQUE,
    route_type VARCHAR(50) NOT NULL,
    source_zone VARCHAR(100),
    destination_zone VARCHAR(100),
    broker_nodes JSONB DEFAULT '[]',
    bank_rails JSONB DEFAULT '[]',
    cross_border_config JSONB DEFAULT '{}',
    priority INTEGER DEFAULT 100,
    is_active BOOLEAN DEFAULT TRUE,
    max_amount NUMERIC(38, 18),
    min_amount NUMERIC(38, 18) DEFAULT 0,
    supported_currencies VARCHAR(255)[] DEFAULT ARRAY['USD', 'EUR', 'ZAR', 'BTC', 'ETH'],
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_routes_priority CHECK (priority >= 0 AND priority <= 1000),
    CONSTRAINT chk_routes_type CHECK (route_type IN ('GLOBAL>LOCAL', 'LOCAL>GLOBAL', 'MIRROR', 'DIRECT', 'BRIDGE'))
);

CREATE INDEX IF NOT EXISTS idx_routes_route_type ON routes(route_type);
CREATE INDEX IF NOT EXISTS idx_routes_is_active ON routes(is_active);
CREATE INDEX IF NOT EXISTS idx_routes_source_zone ON routes(source_zone);
CREATE INDEX IF NOT EXISTS idx_routes_destination_zone ON routes(destination_zone);

-- ============================================================================
-- AUDIT_RECORDS TABLE
-- Stores audit stamps and compliance records from koreaudit
-- ============================================================================
CREATE TABLE IF NOT EXISTS audit_records (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity VARCHAR(255) NOT NULL,
    entity_id UUID,
    entity_type VARCHAR(50) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(50) DEFAULT 'PENDING',
    compliance_profile VARCHAR(100) DEFAULT 'default',
    kyc_status VARCHAR(50),
    aml_status VARCHAR(50),
    ofac_status VARCHAR(50),
    basel_iii_status VARCHAR(50),
    fatf_status VARCHAR(50),
    signature VARCHAR(512),
    signed_by VARCHAR(255),
    signed_at TIMESTAMPTZ,
    rejection_reason TEXT,
    metadata JSONB DEFAULT '{}',
    ts TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_audit_records_status CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'REVIEW_REQUIRED', 'EXPIRED')),
    CONSTRAINT chk_audit_records_entity_type CHECK (entity_type IN ('VALUATION', 'LIQUIDITY_TOKEN', 'POST', 'TRANSFER', 'VAULT'))
);

CREATE INDEX IF NOT EXISTS idx_audit_records_entity ON audit_records(entity);
CREATE INDEX IF NOT EXISTS idx_audit_records_entity_id ON audit_records(entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_records_status ON audit_records(status);
CREATE INDEX IF NOT EXISTS idx_audit_records_ts ON audit_records(ts);
CREATE INDEX IF NOT EXISTS idx_audit_records_compliance_profile ON audit_records(compliance_profile);

-- ============================================================================
-- POSTS TABLE
-- Stores broadcast posts from koreglobal
-- ============================================================================
CREATE TABLE IF NOT EXISTS posts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    token_id UUID NOT NULL REFERENCES liquidity_tokens(id) ON DELETE RESTRICT,
    audit_id UUID REFERENCES audit_records(id),
    route VARCHAR(255) NOT NULL,
    flows VARCHAR(50)[] DEFAULT ARRAY['GLOBAL>LOCAL', 'LOCAL>GLOBAL', 'MIRROR'],
    status VARCHAR(50) DEFAULT 'PENDING',
    priority VARCHAR(20) DEFAULT 'NORMAL',
    post_meta JSONB DEFAULT '{}',
    broadcast_nodes JSONB DEFAULT '[]',
    settlement_receipts JSONB DEFAULT '[]',
    retry_count INTEGER DEFAULT 0,
    max_retries INTEGER DEFAULT 5,
    last_error TEXT,
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_posts_status CHECK (status IN ('PENDING', 'ACCEPTED', 'BROADCASTING', 'SETTLED', 'FAILED', 'REVOKED', 'STALLED')),
    CONSTRAINT chk_posts_priority CHECK (priority IN ('LOW', 'NORMAL', 'HIGH', 'CRITICAL'))
);

CREATE INDEX IF NOT EXISTS idx_posts_token_id ON posts(token_id);
CREATE INDEX IF NOT EXISTS idx_posts_audit_id ON posts(audit_id);
CREATE INDEX IF NOT EXISTS idx_posts_status ON posts(status);
CREATE INDEX IF NOT EXISTS idx_posts_route ON posts(route);
CREATE INDEX IF NOT EXISTS idx_posts_created_at ON posts(created_at);
CREATE INDEX IF NOT EXISTS idx_posts_priority ON posts(priority);

-- ============================================================================
-- ORCHESTRATION_FLOWS TABLE
-- Stores orchestration flow state for kore-orch
-- ============================================================================
CREATE TABLE IF NOT EXISTS orchestration_flows (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    flow_type VARCHAR(50) NOT NULL,
    valuation_id UUID REFERENCES valuations(id),
    token_id UUID REFERENCES liquidity_tokens(id),
    audit_id UUID REFERENCES audit_records(id),
    post_id UUID REFERENCES posts(id),
    status VARCHAR(50) DEFAULT 'INITIATED',
    current_step VARCHAR(100),
    steps_completed JSONB DEFAULT '[]',
    steps_pending JSONB DEFAULT '[]',
    operator VARCHAR(255),
    idempotency_key VARCHAR(255) UNIQUE,
    error_message TEXT,
    metadata JSONB DEFAULT '{}',
    started_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    CONSTRAINT chk_orchestration_flows_status CHECK (status IN ('INITIATED', 'IN_PROGRESS', 'COMPLETED', 'FAILED', 'ROLLED_BACK'))
);

CREATE INDEX IF NOT EXISTS idx_orchestration_flows_flow_type ON orchestration_flows(flow_type);
CREATE INDEX IF NOT EXISTS idx_orchestration_flows_status ON orchestration_flows(status);
CREATE INDEX IF NOT EXISTS idx_orchestration_flows_idempotency_key ON orchestration_flows(idempotency_key);
CREATE INDEX IF NOT EXISTS idx_orchestration_flows_started_at ON orchestration_flows(started_at);

-- ============================================================================
-- REVOCATIONS TABLE
-- Stores revocation records for rollback and safety
-- ============================================================================
CREATE TABLE IF NOT EXISTS revocations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    post_id UUID NOT NULL REFERENCES posts(id) ON DELETE RESTRICT,
    reason TEXT NOT NULL,
    operator VARCHAR(255) NOT NULL,
    reversal_instructions JSONB DEFAULT '{}',
    counterparty_responses JSONB DEFAULT '[]',
    status VARCHAR(50) DEFAULT 'INITIATED',
    auto_recoil_triggered BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    CONSTRAINT chk_revocations_status CHECK (status IN ('INITIATED', 'IN_PROGRESS', 'COMPLETED', 'FAILED', 'PARTIAL'))
);

CREATE INDEX IF NOT EXISTS idx_revocations_post_id ON revocations(post_id);
CREATE INDEX IF NOT EXISTS idx_revocations_status ON revocations(status);
CREATE INDEX IF NOT EXISTS idx_revocations_created_at ON revocations(created_at);

-- ============================================================================
-- RECURSIVE_MIRROR_ATTEMPTS TABLE
-- Stores recursive mirror escalation attempts
-- ============================================================================
CREATE TABLE IF NOT EXISTS recursive_mirror_attempts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    post_id UUID NOT NULL REFERENCES posts(id) ON DELETE RESTRICT,
    attempt_number INTEGER NOT NULL,
    max_attempts INTEGER DEFAULT 5,
    backoff_ms INTEGER DEFAULT 2000,
    alternative_routes JSONB DEFAULT '[]',
    broadcast_ttl INTEGER,
    mirror_reconciliation JSONB DEFAULT '{}',
    status VARCHAR(50) DEFAULT 'PENDING',
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    CONSTRAINT chk_recursive_mirror_status CHECK (status IN ('PENDING', 'IN_PROGRESS', 'SUCCESS', 'FAILED', 'EXHAUSTED'))
);

CREATE INDEX IF NOT EXISTS idx_recursive_mirror_post_id ON recursive_mirror_attempts(post_id);
CREATE INDEX IF NOT EXISTS idx_recursive_mirror_status ON recursive_mirror_attempts(status);

-- ============================================================================
-- DEFAULT ROUTES SEED DATA
-- ============================================================================
INSERT INTO routes (route_name, route_type, source_zone, destination_zone, broker_nodes, bank_rails, priority, supported_currencies)
VALUES 
    ('BEIJING_TO_GLOBAL', 'LOCAL>GLOBAL', 'BEIJING', 'GLOBAL', '["broker-beijing-01", "broker-beijing-02"]', '["SWIFT", "RTGS"]', 100, ARRAY['USD', 'EUR', 'CNY', 'BTC', 'ETH']),
    ('GLOBAL_TO_LOCAL', 'GLOBAL>LOCAL', 'GLOBAL', 'LOCAL', '["broker-global-01", "broker-global-02"]', '["SWIFT", "RTGS", "ACH"]', 100, ARRAY['USD', 'EUR', 'ZAR', 'BTC', 'ETH']),
    ('MIRROR_PRIMARY', 'MIRROR', 'ANY', 'ANY', '["mirror-node-01", "mirror-node-02", "mirror-node-03"]', '[]', 50, ARRAY['USD', 'EUR', 'ZAR', 'BTC', 'ETH', 'USDT']),
    ('DIRECT_SETTLEMENT', 'DIRECT', 'KORENET', 'KORENET', '[]', '["INTERNAL"]', 200, ARRAY['USD', 'EUR', 'ZAR', 'BTC', 'ETH', 'USDT']),
    ('CROSS_CHAIN_BRIDGE', 'BRIDGE', 'BLOCKCHAIN', 'BLOCKCHAIN', '["bridge-eth-btc", "bridge-tron-eth"]', '[]', 150, ARRAY['BTC', 'ETH', 'USDT', 'TRX'])
ON CONFLICT (route_name) DO NOTHING;

-- ============================================================================
-- FUNCTIONS AND TRIGGERS
-- ============================================================================

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply updated_at triggers
DROP TRIGGER IF EXISTS update_valuations_updated_at ON valuations;
CREATE TRIGGER update_valuations_updated_at
    BEFORE UPDATE ON valuations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_liquidity_tokens_updated_at ON liquidity_tokens;
CREATE TRIGGER update_liquidity_tokens_updated_at
    BEFORE UPDATE ON liquidity_tokens
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_routes_updated_at ON routes;
CREATE TRIGGER update_routes_updated_at
    BEFORE UPDATE ON routes
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_posts_updated_at ON posts;
CREATE TRIGGER update_posts_updated_at
    BEFORE UPDATE ON posts
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Function to check idempotency for orchestration flows
CREATE OR REPLACE FUNCTION check_orchestration_idempotency(p_idempotency_key VARCHAR)
RETURNS UUID AS $$
DECLARE
    existing_id UUID;
BEGIN
    SELECT id INTO existing_id
    FROM orchestration_flows
    WHERE idempotency_key = p_idempotency_key;
    
    RETURN existing_id;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- GRANTS (adjust role names as needed)
-- ============================================================================
-- GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO korenet_app;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO korenet_app;

COMMENT ON TABLE valuations IS 'Stores valuation anchors from Beijing and other sources for korequantum';
COMMENT ON TABLE liquidity_tokens IS 'Stores liquidity tokens generated from valuations by korequantum';
COMMENT ON TABLE routes IS 'Stores routing configuration for koreglobal service';
COMMENT ON TABLE audit_records IS 'Stores audit stamps and compliance records from koreaudit';
COMMENT ON TABLE posts IS 'Stores broadcast posts and settlement status from koreglobal';
COMMENT ON TABLE orchestration_flows IS 'Stores orchestration flow state for kore-orch controller';
COMMENT ON TABLE revocations IS 'Stores revocation records for rollback and safety procedures';
COMMENT ON TABLE recursive_mirror_attempts IS 'Stores recursive mirror escalation attempts for stalled posts';
