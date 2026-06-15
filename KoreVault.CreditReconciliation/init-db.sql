
CREATE TABLE IF NOT EXISTS blockchain_transactions (
    id SERIAL PRIMARY KEY,
    tx_hash VARCHAR(255) UNIQUE NOT NULL,
    currency VARCHAR(10) NOT NULL,
    from_address VARCHAR(255) NOT NULL,
    to_address VARCHAR(255) NOT NULL,
    amount DECIMAL(28, 8) NOT NULL,
    confirmations INT DEFAULT 0,
    status VARCHAR(50) DEFAULT 'pending',
    user_id VARCHAR(255),
    vault_id VARCHAR(255),
    credited_at TIMESTAMP,
    detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    error_message TEXT,
    retry_count INT DEFAULT 0,
    CONSTRAINT chk_status CHECK (status IN ('pending', 'confirmed', 'credited', 'failed'))
);

CREATE TABLE IF NOT EXISTS credit_audit (
    id SERIAL PRIMARY KEY,
    tx_hash VARCHAR(255),
    user_id VARCHAR(255),
    vault_id VARCHAR(255),
    action VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL,
    details JSONB,
    processing_time_ms INT,
    notification_sent BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_audit_status CHECK (status IN ('success', 'failed', 'pending'))
);

CREATE TABLE IF NOT EXISTS vault_balances (
    vault_id VARCHAR(255) PRIMARY KEY,
    currency VARCHAR(10) NOT NULL,
    balance_cents BIGINT DEFAULT 0,
    pending_credits_cents BIGINT DEFAULT 0,
    pending_debits_cents BIGINT DEFAULT 0,
    is_locked BOOLEAN DEFAULT false,
    lock_reason TEXT,
    locked_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    version INT DEFAULT 0
);

CREATE TABLE IF NOT EXISTS reconciliation_reports (
    id SERIAL PRIMARY KEY,
    report_date DATE NOT NULL,
    report_type VARCHAR(50) NOT NULL,
    total_transactions INT DEFAULT 0,
    total_amount DECIMAL(28, 8) DEFAULT 0,
    uncredited_count INT DEFAULT 0,
    failed_count INT DEFAULT 0,
    report_data JSONB,
    sent_email BOOLEAN DEFAULT false,
    sent_dashboard BOOLEAN DEFAULT false,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_report_type CHECK (report_type IN ('daily', 'hourly', 'weekly', 'monthly'))
);

CREATE TABLE IF NOT EXISTS monitored_addresses (
    id SERIAL PRIMARY KEY,
    address VARCHAR(255) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    user_id VARCHAR(255),
    vault_id VARCHAR(255),
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(address, currency)
);

CREATE INDEX IF NOT EXISTS idx_blockchain_tx_hash ON blockchain_transactions(tx_hash);
CREATE INDEX IF NOT EXISTS idx_blockchain_status ON blockchain_transactions(status);
CREATE INDEX IF NOT EXISTS idx_blockchain_user_id ON blockchain_transactions(user_id);
CREATE INDEX IF NOT EXISTS idx_blockchain_currency ON blockchain_transactions(currency);
CREATE INDEX IF NOT EXISTS idx_blockchain_detected_at ON blockchain_transactions(detected_at);

CREATE INDEX IF NOT EXISTS idx_audit_tx_hash ON credit_audit(tx_hash);
CREATE INDEX IF NOT EXISTS idx_audit_user_id ON credit_audit(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_created_at ON credit_audit(created_at);
CREATE INDEX IF NOT EXISTS idx_audit_status ON credit_audit(status);

CREATE INDEX IF NOT EXISTS idx_vault_currency ON vault_balances(currency);
CREATE INDEX IF NOT EXISTS idx_vault_locked ON vault_balances(is_locked);

CREATE INDEX IF NOT EXISTS idx_report_date ON reconciliation_reports(report_date);
CREATE INDEX IF NOT EXISTS idx_report_type ON reconciliation_reports(report_type);

CREATE INDEX IF NOT EXISTS idx_monitored_currency ON monitored_addresses(currency);
CREATE INDEX IF NOT EXISTS idx_monitored_active ON monitored_addresses(is_active);
CREATE INDEX IF NOT EXISTS idx_monitored_user_id ON monitored_addresses(user_id);

INSERT INTO monitored_addresses (address, currency, user_id, vault_id) VALUES
('0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb', 'ETH', 'test_user_1', 'test_user_1-ETH'),
('0xdAC17F958D2ee523a2206206994597C13D831ec7', 'USDT', 'test_user_1', 'test_user_1-USDT')
ON CONFLICT (address, currency) DO NOTHING;
