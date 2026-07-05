-- Migration: CreateKoreIdAnchorsTable
-- Created: 2025-12-07
-- Description: Creates the kore_id_anchors table for anchoring transactions to KoreIDs
-- Part of: KoreLedger Re-Anchor Procedure

CREATE TABLE IF NOT EXISTS kore_id_anchors (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    kore_id VARCHAR(34) NOT NULL,
    vault_id VARCHAR(100),
    ledger_account_id VARCHAR(100),
    beneficiary_id VARCHAR(100),
    
    -- External References
    uetr VARCHAR(36),
    mt103_reference VARCHAR(100),
    iso20022_msg_id VARCHAR(100),
    pacs008_msg_id VARCHAR(100),
    payment_id VARCHAR(100),
    settlement_reference VARCHAR(100),
    
    -- Anchor Information
    anchor_type VARCHAR(50) NOT NULL,
    anchor_status VARCHAR(50) NOT NULL DEFAULT 'ACTIVE',
    
    -- Financial Information
    amount DECIMAL(18,2),
    currency VARCHAR(3),
    
    -- Source Tracking
    source_system VARCHAR(100),
    source_transaction_id VARCHAR(100),
    
    -- Re-anchor Tracking
    is_reanchored BOOLEAN NOT NULL DEFAULT FALSE,
    reanchor_job_id VARCHAR(100),
    reanchored_at TIMESTAMP WITH TIME ZONE,
    
    -- Metadata
    metadata TEXT,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE,
    
    -- Row version for optimistic concurrency
    row_version BYTEA,
    
    -- Constraints
    CONSTRAINT chk_anchor_type CHECK (anchor_type IN ('SETTLEMENT', 'PAYMENT', 'TRANSFER', 'CREDIT', 'DEBIT', 'REVERSAL', 'ADJUSTMENT')),
    CONSTRAINT chk_anchor_status CHECK (anchor_status IN ('ACTIVE', 'INACTIVE', 'PENDING', 'REANCHORED', 'ORPHANED'))
);

-- Create indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_kore_id ON kore_id_anchors(kore_id);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_vault_id ON kore_id_anchors(vault_id);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_ledger_account_id ON kore_id_anchors(ledger_account_id);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_beneficiary_id ON kore_id_anchors(beneficiary_id);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_uetr ON kore_id_anchors(uetr);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_mt103_reference ON kore_id_anchors(mt103_reference);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_iso20022_msg_id ON kore_id_anchors(iso20022_msg_id);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_payment_id ON kore_id_anchors(payment_id);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_anchor_status ON kore_id_anchors(anchor_status);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_created_at ON kore_id_anchors(created_at);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_is_reanchored ON kore_id_anchors(is_reanchored);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_kore_id_vault_id ON kore_id_anchors(kore_id, vault_id);
CREATE INDEX IF NOT EXISTS idx_kore_id_anchors_uetr_kore_id ON kore_id_anchors(uetr, kore_id);

-- Add comment to table
COMMENT ON TABLE kore_id_anchors IS 'Anchors transactions to KoreIDs, VaultIds, LedgerAccounts, and Beneficiaries for the KoreLedger Re-Anchor system';
