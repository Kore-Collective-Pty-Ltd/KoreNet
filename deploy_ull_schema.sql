-- ULL (Universal Liquidity Ledger) PostgreSQL Schema
-- Version: 7.7.7
-- Date: 2025-10-02

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ULL Ledger Entries - All transactions with KoreID
CREATE TABLE IF NOT EXISTS ull_ledger_entries (
    entry_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    kore_id VARCHAR(34) NOT NULL,
    account_id UUID NOT NULL,
    asset_type VARCHAR(20),
    currency VARCHAR(3),
    amount DECIMAL(28,8) NOT NULL,
    balance_after DECIMAL(28,8) NOT NULL,
    entry_type VARCHAR(20) NOT NULL,
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    metadata JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_entry_type CHECK (entry_type IN ('credit', 'debit', 'transfer', 'fee', 'settlement'))
);

CREATE INDEX idx_ull_ledger_kore_id ON ull_ledger_entries(kore_id);
CREATE INDEX idx_ull_ledger_account_id ON ull_ledger_entries(account_id);
CREATE INDEX idx_ull_ledger_timestamp ON ull_ledger_entries(timestamp DESC);
CREATE INDEX idx_ull_ledger_currency ON ull_ledger_entries(currency);

-- ULL Liquidity Pools - Regional and global pools
CREATE TABLE IF NOT EXISTS ull_liquidity_pools (
    pool_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    pool_name VARCHAR(100) NOT NULL UNIQUE,
    asset_class VARCHAR(20) NOT NULL,
    region VARCHAR(20),
    total_liquidity DECIMAL(28,8) DEFAULT 0,
    available_liquidity DECIMAL(28,8) DEFAULT 0,
    reserved_liquidity DECIMAL(28,8) DEFAULT 0,
    utilization_rate DECIMAL(5,2) DEFAULT 0,
    yield_rate DECIMAL(8,4) DEFAULT 0,
    risk_score DECIMAL(5,2) DEFAULT 0,
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_pool_status CHECK (status IN ('active', 'suspended', 'closed'))
);

CREATE INDEX idx_ull_pools_region ON ull_liquidity_pools(region);
CREATE INDEX idx_ull_pools_asset_class ON ull_liquidity_pools(asset_class);

-- ULL Smart Card Accounts - Card-based liquidity accounts
CREATE TABLE IF NOT EXISTS ull_smart_card_accounts (
    card_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    pan_token VARCHAR(255) NOT NULL UNIQUE,
    pool_id UUID REFERENCES ull_liquidity_pools(pool_id),
    account_id UUID NOT NULL,
    balance DECIMAL(18,2) DEFAULT 0,
    currency VARCHAR(3) NOT NULL,
    card_type VARCHAR(20) NOT NULL,
    card_network VARCHAR(20),
    bin_number VARCHAR(8),
    status VARCHAR(20) DEFAULT 'active',
    issued_at TIMESTAMPTZ DEFAULT NOW(),
    expires_at TIMESTAMPTZ,
    metadata JSONB,
    CONSTRAINT chk_card_type CHECK (card_type IN ('virtual_prepaid', 'virtual_credit', 'physical_secure_card', 'corporate_card', 'merchant_settlement_card')),
    CONSTRAINT chk_card_status CHECK (status IN ('active', 'suspended', 'expired', 'cancelled'))
);

CREATE INDEX idx_ull_cards_pan_token ON ull_smart_card_accounts(pan_token);
CREATE INDEX idx_ull_cards_pool_id ON ull_smart_card_accounts(pool_id);
CREATE INDEX idx_ull_cards_account_id ON ull_smart_card_accounts(account_id);

-- ULL FX Positions - Foreign exchange exposure tracking
CREATE TABLE IF NOT EXISTS ull_fx_positions (
    position_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    account_id UUID NOT NULL,
    base_currency VARCHAR(3) NOT NULL,
    quote_currency VARCHAR(3) NOT NULL,
    position_size DECIMAL(28,8) NOT NULL,
    entry_rate DECIMAL(18,8) NOT NULL,
    current_rate DECIMAL(18,8),
    unrealized_pnl DECIMAL(28,8) DEFAULT 0,
    realized_pnl DECIMAL(28,8) DEFAULT 0,
    hedge_contract_id UUID,
    position_type VARCHAR(20) NOT NULL,
    opened_at TIMESTAMPTZ DEFAULT NOW(),
    closed_at TIMESTAMPTZ,
    status VARCHAR(20) DEFAULT 'open',
    CONSTRAINT chk_position_type CHECK (position_type IN ('long', 'short', 'hedged')),
    CONSTRAINT chk_position_status CHECK (status IN ('open', 'closed', 'expired'))
);

CREATE INDEX idx_ull_fx_account_id ON ull_fx_positions(account_id);
CREATE INDEX idx_ull_fx_currency_pair ON ull_fx_positions(base_currency, quote_currency);
CREATE INDEX idx_ull_fx_status ON ull_fx_positions(status);

-- ULL Yield Analytics - Velocity and yield metrics
CREATE TABLE IF NOT EXISTS ull_yield_analytics (
    analytics_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    pool_id UUID REFERENCES ull_liquidity_pools(pool_id),
    period_start TIMESTAMPTZ NOT NULL,
    period_end TIMESTAMPTZ NOT NULL,
    transaction_count INTEGER DEFAULT 0,
    transaction_volume DECIMAL(28,8) DEFAULT 0,
    avg_transaction_size DECIMAL(28,8) DEFAULT 0,
    velocity_score DECIMAL(8,4) DEFAULT 0,
    yield_generated DECIMAL(28,8) DEFAULT 0,
    yield_rate DECIMAL(8,4) DEFAULT 0,
    utilization_rate DECIMAL(5,2) DEFAULT 0,
    efficiency_score DECIMAL(5,2) DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_ull_analytics_pool_id ON ull_yield_analytics(pool_id);
CREATE INDEX idx_ull_analytics_period ON ull_yield_analytics(period_start, period_end);

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO korenet;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO korenet;

-- Comments
COMMENT ON TABLE ull_ledger_entries IS 'Universal Liquidity Ledger - All financial transactions with KoreID tracking';
COMMENT ON TABLE ull_liquidity_pools IS 'Regional and global liquidity pools for cross-asset management';
COMMENT ON TABLE ull_smart_card_accounts IS 'Smart card accounts linked to liquidity pools';
COMMENT ON TABLE ull_fx_positions IS 'Foreign exchange position tracking and PnL calculation';
COMMENT ON TABLE ull_yield_analytics IS 'Velocity and yield analytics for liquidity pools';
