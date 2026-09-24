CREATE TABLE IF NOT EXISTS settlement_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    payment_id VARCHAR(255) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    gl_posted BOOLEAN NOT NULL DEFAULT FALSE,
    amount DECIMAL(18, 2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    customer_id VARCHAR(255),
    customer_name VARCHAR(500),
    vault_id VARCHAR(255),
    bank_id VARCHAR(255),
    bank_name VARCHAR(500),
    bank_bic VARCHAR(11),
    settlement_reference VARCHAR(255),
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    settled_at TIMESTAMP,
    posted_at TIMESTAMP,
    reconciled_at TIMESTAMP,
    error_message TEXT,
    retry_count INT NOT NULL DEFAULT 0,
    metadata JSONB,
    CONSTRAINT chk_status CHECK (status IN ('PENDING', 'PROCESSING', 'INITIATED', 'COMPLETED', 'SETTLED', 'FAILED', 'REVERSED', 'DISPUTED', 'NOT_FOUND'))
);

CREATE INDEX IF NOT EXISTS idx_settlement_status_glposted ON settlement_transactions(status, gl_posted);
CREATE INDEX IF NOT EXISTS idx_settlement_payment_id ON settlement_transactions(payment_id);
CREATE INDEX IF NOT EXISTS idx_settlement_created_at ON settlement_transactions(created_at);
CREATE INDEX IF NOT EXISTS idx_settlement_customer_id ON settlement_transactions(customer_id);
CREATE INDEX IF NOT EXISTS idx_settlement_bank_id ON settlement_transactions(bank_id);
