CREATE TABLE ledger_entries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    settlement_id TEXT NOT NULL,
    execution_id TEXT NOT NULL,
    
    account_from TEXT NOT NULL,
    account_to TEXT NOT NULL,
    currency TEXT NOT NULL,
    amount NUMERIC(30,8) NOT NULL,
    equivalent_amount NUMERIC(30,18),
    debit BOOLEAN NOT NULL,
    transaction_type TEXT NOT NULL,
    reference TEXT NOT NULL,
    
    approval_required BOOLEAN DEFAULT FALSE,
    approval_received BOOLEAN DEFAULT FALSE,
    approver_address TEXT,
    compliance_status TEXT NOT NULL,
    
    audit_keccak TEXT UNIQUE NOT NULL,
    audit_sha256 TEXT,
    initiator_signature TEXT NOT NULL,
    approver_signature TEXT,
    anchor_tx TEXT,
    settlement_tx TEXT,
    
    status TEXT NOT NULL,
    clearing_timestamp TIMESTAMPTZ,
    settlement_timestamp TIMESTAMPTZ,
    value_date DATE NOT NULL,
    
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    created_by TEXT NOT NULL,
    
    CONSTRAINT valid_amount CHECK (amount > 0),
    CONSTRAINT valid_status CHECK (status IN ('PENDING', 'CLEARED', 'SETTLED', 'FAILED', 'REVERSED'))
);

CREATE INDEX idx_ledger_settlement_id ON ledger_entries(settlement_id);
CREATE INDEX idx_ledger_audit_keccak ON ledger_entries(audit_keccak);
CREATE INDEX idx_ledger_status ON ledger_entries(status);
CREATE INDEX idx_ledger_value_date ON ledger_entries(value_date);
CREATE INDEX idx_ledger_created_at ON ledger_entries(created_at);

CREATE TABLE settlement_audit_trail (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    settlement_id TEXT NOT NULL,
    audit_keccak TEXT NOT NULL,
    action TEXT NOT NULL,
    actor_address TEXT NOT NULL,
    transaction_hash TEXT,
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    metadata JSONB,
    
    FOREIGN KEY (audit_keccak) REFERENCES ledger_entries(audit_keccak)
);

CREATE TABLE compliance_oversight (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    settlement_id TEXT NOT NULL,
    oversight_type TEXT NOT NULL,
    check_status TEXT NOT NULL,
    officer_id TEXT NOT NULL,
    check_timestamp TIMESTAMPTZ DEFAULT NOW(),
    notes TEXT,
    expiry_date TIMESTAMPTZ,
    
    FOREIGN KEY (settlement_id) REFERENCES ledger_entries(settlement_id)
);

CREATE VIEW settlement_monitoring AS
SELECT 
    le.settlement_id,
    le.execution_id,
    le.amount,
    le.currency,
    le.status,
    le.clearing_timestamp,
    le.settlement_timestamp,
    le.audit_keccak,
    le.anchor_tx,
    le.settlement_tx,
    le.approval_required,
    le.approval_received,
    COUNT(sat.id) as audit_trail_entries
FROM ledger_entries le
LEFT JOIN settlement_audit_trail sat ON le.audit_keccak = sat.audit_keccak
GROUP BY 
    le.settlement_id, le.execution_id, le.amount, le.currency, 
    le.status, le.clearing_timestamp, le.settlement_timestamp,
    le.audit_keccak, le.anchor_tx, le.settlement_tx,
    le.approval_required, le.approval_received;

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_ledger_entries_updated_at 
    BEFORE UPDATE ON ledger_entries 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();
