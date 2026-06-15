CREATE VIEW settlement_summary AS
SELECT 
    settlement_id,
    execution_id,
    SUM(CASE WHEN debit = TRUE THEN amount ELSE 0 END) as total_debits,
    SUM(CASE WHEN debit = FALSE THEN amount ELSE 0 END) as total_credits,
    currency,
    status,
    MIN(created_at) as first_entry,
    MAX(updated_at) as last_update,
    COUNT(*) as entry_count
FROM ledger_entries
GROUP BY settlement_id, execution_id, currency, status;

CREATE VIEW pending_approvals AS
SELECT 
    le.id,
    le.settlement_id,
    le.execution_id,
    le.amount,
    le.currency,
    le.account_from,
    le.account_to,
    le.created_at,
    le.value_date,
    EXTRACT(EPOCH FROM (NOW() - le.created_at))/3600 as hours_pending
FROM ledger_entries le
WHERE le.approval_required = TRUE 
  AND le.approval_received = FALSE
  AND le.status = 'PENDING'
ORDER BY le.created_at DESC;

CREATE VIEW high_value_settlements AS
SELECT 
    le.settlement_id,
    le.execution_id,
    le.amount,
    le.currency,
    le.status,
    le.approval_required,
    le.approval_received,
    le.approver_address,
    le.created_at,
    le.settlement_timestamp
FROM ledger_entries le
WHERE le.amount >= 5000000
ORDER BY le.amount DESC;

CREATE VIEW compliance_status_report AS
SELECT 
    le.settlement_id,
    le.compliance_status,
    co.oversight_type,
    co.check_status,
    co.officer_id,
    co.check_timestamp,
    co.expiry_date,
    CASE 
        WHEN co.expiry_date < NOW() THEN 'EXPIRED'
        WHEN co.expiry_date < NOW() + INTERVAL '30 days' THEN 'EXPIRING_SOON'
        ELSE 'VALID'
    END as validity_status
FROM ledger_entries le
LEFT JOIN compliance_oversight co ON le.settlement_id = co.settlement_id
WHERE le.compliance_status IN ('CLEARED', 'PENDING', 'REVIEW_REQUIRED');

CREATE VIEW settlement_audit_timeline AS
SELECT 
    sat.settlement_id,
    sat.action,
    sat.actor_address,
    sat.timestamp,
    sat.transaction_hash,
    le.amount,
    le.currency,
    le.status
FROM settlement_audit_trail sat
JOIN ledger_entries le ON sat.audit_keccak = le.audit_keccak
ORDER BY sat.timestamp DESC;

CREATE VIEW daily_settlement_metrics AS
SELECT 
    DATE(created_at) as settlement_date,
    currency,
    COUNT(*) as transaction_count,
    SUM(amount) as total_volume,
    AVG(amount) as avg_transaction_size,
    COUNT(CASE WHEN status = 'SETTLED' THEN 1 END) as settled_count,
    COUNT(CASE WHEN status = 'FAILED' THEN 1 END) as failed_count,
    COUNT(CASE WHEN approval_required = TRUE THEN 1 END) as approval_required_count
FROM ledger_entries
GROUP BY DATE(created_at), currency
ORDER BY settlement_date DESC, currency;

CREATE VIEW blockchain_anchoring_status AS
SELECT 
    le.settlement_id,
    le.execution_id,
    le.audit_keccak,
    le.anchor_tx,
    le.settlement_tx,
    le.status,
    CASE 
        WHEN le.anchor_tx IS NOT NULL AND le.settlement_tx IS NOT NULL THEN 'FULLY_ANCHORED'
        WHEN le.anchor_tx IS NOT NULL THEN 'HASH_ANCHORED'
        ELSE 'NOT_ANCHORED'
    END as anchor_status,
    le.created_at,
    le.settlement_timestamp
FROM ledger_entries le
WHERE le.status IN ('ANCHORED', 'SETTLED')
ORDER BY le.created_at DESC;
