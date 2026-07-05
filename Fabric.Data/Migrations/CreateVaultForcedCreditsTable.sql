-- Migration: CreateVaultForcedCreditsTable
-- Created: 2025-11-27
-- Description: Creates the vault_forced_credits table for tracking forced credit operations

CREATE TABLE IF NOT EXISTS vault_forced_credits (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    vault_id VARCHAR(100) NOT NULL,
    correlation_id VARCHAR(100) NOT NULL UNIQUE,
    uetr VARCHAR(36),
    amount DECIMAL(18,2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    
    -- Beneficiary Information
    beneficiary_name VARCHAR(255),
    beneficiary_account_number VARCHAR(50),
    beneficiary_iban VARCHAR(34),
    target_bank_name VARCHAR(255),
    target_bank_swift VARCHAR(11),
    target_bank_branch VARCHAR(100),
    
    -- Settlement Information
    settlement_reference VARCHAR(100),
    usi_id VARCHAR(100),
    
    -- Status tracking
    status VARCHAR(50) NOT NULL DEFAULT 'PENDING',
    classification VARCHAR(50),
    
    -- LICK Signatures
    sovereign_lick_signature VARCHAR(256),
    standard_lick_signature VARCHAR(256),
    universal_lick_signature VARCHAR(256),
    
    -- Bank-side tracking
    bank_common_account_status VARCHAR(50),
    bank_suspense_status VARCHAR(50),
    customer_ledger_status VARCHAR(50),
    visibility_status VARCHAR(50),
    is_spendable BOOLEAN DEFAULT FALSE,
    
    -- Error tracking
    last_error VARCHAR(1000),
    retry_count INTEGER DEFAULT 0,
    
    -- Metadata
    metadata TEXT,
    initiator_kore_id VARCHAR(100),
    priority VARCHAR(20),
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE,
    settled_at TIMESTAMP WITH TIME ZONE,
    posted_at TIMESTAMP WITH TIME ZONE,
    visible_at TIMESTAMP WITH TIME ZONE,
    
    -- Row version for optimistic concurrency
    row_version BYTEA
);

-- Create indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_vault_id ON vault_forced_credits(vault_id);
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_uetr ON vault_forced_credits(uetr);
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_status ON vault_forced_credits(status);
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_classification ON vault_forced_credits(classification);
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_created_at ON vault_forced_credits(created_at);
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_target_bank_name ON vault_forced_credits(target_bank_name);
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_currency ON vault_forced_credits(currency);
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_vault_status ON vault_forced_credits(vault_id, status);
CREATE INDEX IF NOT EXISTS idx_vault_forced_credits_created_status ON vault_forced_credits(created_at, status);

-- Add comment to table
COMMENT ON TABLE vault_forced_credits IS 'Tracks forced credit operations from vault to beneficiary end-to-end';
