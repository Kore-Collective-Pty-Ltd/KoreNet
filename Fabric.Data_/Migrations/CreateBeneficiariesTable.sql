-- Migration: CreateBeneficiariesTable
-- Created: 2025-12-07
-- Description: Creates the beneficiaries table for tracking beneficiary information
-- Part of: KoreLedger Re-Anchor Procedure

CREATE TABLE IF NOT EXISTS beneficiaries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    beneficiary_id VARCHAR(100) NOT NULL UNIQUE,
    beneficiary_name VARCHAR(255) NOT NULL,
    beneficiary_type VARCHAR(50),
    
    -- Account Information
    account_number VARCHAR(50),
    account_name VARCHAR(255),
    iban VARCHAR(34),
    
    -- Bank Information
    bank_name VARCHAR(255),
    bank_code VARCHAR(20),
    swift_code VARCHAR(11),
    routing_number VARCHAR(20),
    branch_code VARCHAR(20),
    
    -- Address Information
    country_code VARCHAR(2),
    address VARCHAR(500),
    city VARCHAR(100),
    postal_code VARCHAR(20),
    
    -- KoreNet Linkage
    kore_id VARCHAR(34),
    vault_id VARCHAR(100),
    
    -- Compliance Status
    kyc_status VARCHAR(50),
    aml_status VARCHAR(50),
    sanctions_status VARCHAR(50),
    
    -- Verification
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    verified_at TIMESTAMP WITH TIME ZONE,
    verified_by VARCHAR(100),
    
    -- Status
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    
    -- Metadata
    metadata TEXT,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE,
    
    -- Row version for optimistic concurrency
    row_version BYTEA,
    
    -- Constraints
    CONSTRAINT chk_beneficiary_type CHECK (beneficiary_type IN ('INDIVIDUAL', 'CORPORATE', 'FINANCIAL_INSTITUTION', 'GOVERNMENT', 'NGO', 'OTHER')),
    CONSTRAINT chk_kyc_status CHECK (kyc_status IS NULL OR kyc_status IN ('PENDING', 'VERIFIED', 'FAILED', 'EXPIRED', 'NOT_REQUIRED')),
    CONSTRAINT chk_aml_status CHECK (aml_status IS NULL OR aml_status IN ('CLEAR', 'FLAGGED', 'UNDER_REVIEW', 'BLOCKED')),
    CONSTRAINT chk_sanctions_status CHECK (sanctions_status IS NULL OR sanctions_status IN ('CLEAR', 'MATCH', 'POTENTIAL_MATCH', 'UNDER_REVIEW'))
);

-- Create indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_beneficiaries_beneficiary_id ON beneficiaries(beneficiary_id);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_beneficiary_name ON beneficiaries(beneficiary_name);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_account_number ON beneficiaries(account_number);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_iban ON beneficiaries(iban);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_swift_code ON beneficiaries(swift_code);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_kore_id ON beneficiaries(kore_id);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_vault_id ON beneficiaries(vault_id);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_kyc_status ON beneficiaries(kyc_status);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_aml_status ON beneficiaries(aml_status);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_is_active ON beneficiaries(is_active);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_created_at ON beneficiaries(created_at);
CREATE INDEX IF NOT EXISTS idx_beneficiaries_country_code ON beneficiaries(country_code);

-- Add comment to table
COMMENT ON TABLE beneficiaries IS 'Tracks beneficiary information for transaction linking and compliance in the KoreLedger system';
