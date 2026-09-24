-- Migration: CreateAuditLedgerReAnchorTable
-- Created: 2025-12-07
-- Description: Creates the audit_ledger_reanchor table for logging all re-anchor operations
-- Part of: KoreLedger Re-Anchor Procedure

CREATE TABLE IF NOT EXISTS audit_ledger_reanchor (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    reanchor_job_id VARCHAR(100) NOT NULL,
    operation_type VARCHAR(50) NOT NULL,
    source_table VARCHAR(100) NOT NULL,
    source_record_id VARCHAR(100) NOT NULL,
    
    -- Transaction Identifiers
    kore_id VARCHAR(34),
    vault_id VARCHAR(100),
    ledger_account_id VARCHAR(100),
    beneficiary_id VARCHAR(100),
    uetr VARCHAR(36),
    mt103_reference VARCHAR(100),
    iso20022_msg_id VARCHAR(100),
    
    -- Financial Information
    amount DECIMAL(18,2),
    currency VARCHAR(3),
    
    -- Anomaly Information
    anomaly_type VARCHAR(100) NOT NULL,
    anomaly_description VARCHAR(1000),
    
    -- Repair Details
    repair_action VARCHAR(100) NOT NULL,
    repair_details TEXT,
    sql_executed TEXT,
    affected_rows INTEGER NOT NULL DEFAULT 0,
    
    -- State Changes
    previous_kore_id VARCHAR(34),
    new_kore_id VARCHAR(34),
    previous_vault_id VARCHAR(100),
    new_vault_id VARCHAR(100),
    previous_beneficiary_id VARCHAR(100),
    new_beneficiary_id VARCHAR(100),
    
    -- Operator Information
    operator_id VARCHAR(100) NOT NULL,
    operator_name VARCHAR(255),
    
    -- Idempotency
    is_idempotent BOOLEAN NOT NULL DEFAULT TRUE,
    idempotency_key VARCHAR(100),
    was_already_repaired BOOLEAN NOT NULL DEFAULT FALSE,
    
    -- Result
    success BOOLEAN NOT NULL DEFAULT FALSE,
    error_message VARCHAR(1000),
    
    -- Blockchain Anchoring
    kore_chain_anchor_hash VARCHAR(66),
    
    -- Integration
    ull_broadcast_id VARCHAR(100),
    
    -- Metadata
    metadata TEXT,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE,
    
    -- Row version for optimistic concurrency
    row_version BYTEA,
    
    -- Constraints
    CONSTRAINT chk_operation_type CHECK (operation_type IN ('DETECT', 'MAP_EXTERNAL_TO_KOREID', 'MAP_KOREID_TO_VAULT', 'INSERT_TRANSACTION', 'BACKFILL_ANCHOR', 'UPDATE_LINKAGE')),
    CONSTRAINT chk_anomaly_type CHECK (anomaly_type IN ('MISSING_KOREID', 'MISSING_BENEFICIARY', 'MISSING_VAULT_LINKAGE', 'MISSING_LEDGER_LINKAGE', 'ORPHANED_TRANSACTION', 'BALANCE_MISMATCH', 'MISSING_OMNIVIEW_ENTRY', 'EXTERNAL_REF_UNMAPPED'))
);

-- Create indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_reanchor_job_id ON audit_ledger_reanchor(reanchor_job_id);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_source_table ON audit_ledger_reanchor(source_table);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_source_record_id ON audit_ledger_reanchor(source_record_id);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_kore_id ON audit_ledger_reanchor(kore_id);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_vault_id ON audit_ledger_reanchor(vault_id);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_beneficiary_id ON audit_ledger_reanchor(beneficiary_id);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_uetr ON audit_ledger_reanchor(uetr);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_anomaly_type ON audit_ledger_reanchor(anomaly_type);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_success ON audit_ledger_reanchor(success);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_created_at ON audit_ledger_reanchor(created_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_idempotency_key ON audit_ledger_reanchor(idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_source_table_record ON audit_ledger_reanchor(source_table, source_record_id);
CREATE INDEX IF NOT EXISTS idx_audit_ledger_reanchor_operation_created ON audit_ledger_reanchor(operation_type, created_at);

-- Add comment to table
COMMENT ON TABLE audit_ledger_reanchor IS 'Immutable audit trail for all ledger re-anchor operations performed by sp_ReAnchorLedgerTransactions';
