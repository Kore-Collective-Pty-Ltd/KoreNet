CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TABLE blockchain_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tx_hash VARCHAR(255) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    from_address VARCHAR(255) NOT NULL,
    to_address VARCHAR(255) NOT NULL,
    amount DECIMAL(28, 8) NOT NULL,
    confirmations INT DEFAULT 0,
    is_credited BOOLEAN DEFAULT false,
    detected_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    credited_at TIMESTAMP,
    vault_id VARCHAR(255),
    user_id VARCHAR(255),
    status VARCHAR(50) DEFAULT 'PENDING',
    error_message TEXT,
    block_number BIGINT DEFAULT 0,
    block_timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    contract_address VARCHAR(255),
    retry_count INT DEFAULT 0,
    last_retry_at TIMESTAMP
);

CREATE UNIQUE INDEX idx_blockchain_tx_hash_unique ON blockchain_transactions(tx_hash);
CREATE INDEX idx_blockchain_currency_credited ON blockchain_transactions(currency, is_credited);
CREATE INDEX idx_blockchain_to_address ON blockchain_transactions(to_address);
CREATE INDEX idx_blockchain_vault_id ON blockchain_transactions(vault_id);
CREATE INDEX idx_blockchain_status ON blockchain_transactions(status);

CREATE TABLE credit_audit (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    transaction_id UUID,
    user_id VARCHAR(255),
    vault_id VARCHAR(255),
    action VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL,
    amount DECIMAL(28, 8),
    currency VARCHAR(10),
    details TEXT,
    error_message TEXT,
    timestamp TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_audit_transaction_id ON credit_audit(transaction_id);
CREATE INDEX idx_audit_timestamp ON credit_audit(timestamp);
CREATE INDEX idx_audit_status_action ON credit_audit(status, action);

CREATE TABLE vault_balances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vault_id VARCHAR(255) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    balance DECIMAL(28, 8) DEFAULT 0,
    pending_credits DECIMAL(28, 8) DEFAULT 0,
    pending_debits DECIMAL(28, 8) DEFAULT 0,
    is_locked BOOLEAN DEFAULT false,
    lock_reason TEXT,
    locked_at TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX idx_vault_balance_vault_currency ON vault_balances(vault_id, currency);

CREATE TABLE reconciliation_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_date DATE NOT NULL,
    report_type VARCHAR(50) NOT NULL,
    total_transactions_processed INT DEFAULT 0,
    total_amount_processed DECIMAL(28, 8) DEFAULT 0,
    uncredited_count INT DEFAULT 0,
    failed_count INT DEFAULT 0,
    report_details TEXT,
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_report_date ON reconciliation_reports(report_date);
CREATE INDEX idx_report_type ON reconciliation_reports(report_type);
