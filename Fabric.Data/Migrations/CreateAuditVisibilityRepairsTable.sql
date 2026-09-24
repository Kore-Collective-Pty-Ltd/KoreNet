-- Migration: CreateAuditVisibilityRepairsTable
-- Created: 2025-12-06
-- Description: Creates the audit_visibility_repairs table for tracking all visibility repair operations
-- Part of: Universal Visibility Repair Engine v2

CREATE TABLE IF NOT EXISTS audit_visibility_repairs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    repair_job_id VARCHAR(100) NOT NULL,
    operation_type VARCHAR(50) NOT NULL,
    target_entity_type VARCHAR(50) NOT NULL,
    target_entity_id VARCHAR(100) NOT NULL,
    
    -- Transaction Identifiers
    kore_id VARCHAR(34),
    uetr VARCHAR(36),
    vault_id VARCHAR(100),
    beneficiary_id VARCHAR(100),
    
    -- Bank Information
    bank_code VARCHAR(20),
    bank_name VARCHAR(255),
    
    -- State Tracking
    previous_state VARCHAR(50) NOT NULL,
    new_state VARCHAR(50) NOT NULL,
    previous_visibility_status VARCHAR(50),
    new_visibility_status VARCHAR(50),
    
    -- Financial Information
    amount DECIMAL(18,2),
    currency VARCHAR(3),
    
    -- Repair Details
    repair_action VARCHAR(100) NOT NULL,
    repair_details TEXT,
    sql_executed TEXT,
    affected_rows INTEGER NOT NULL DEFAULT 0,
    
    -- Operator Information
    operator_id VARCHAR(100) NOT NULL,
    operator_name VARCHAR(255),
    operator_role VARCHAR(100),
    
    -- Idempotency
    is_idempotent BOOLEAN NOT NULL DEFAULT TRUE,
    idempotency_key VARCHAR(100),
    was_already_repaired BOOLEAN NOT NULL DEFAULT FALSE,
    
    -- Result
    success BOOLEAN NOT NULL DEFAULT FALSE,
    error_message VARCHAR(1000),
    
    -- Blockchain Anchoring
    kore_chain_anchor_hash VARCHAR(66),
    kore_chain_block_number VARCHAR(20),
    
    -- Integration
    ull_broadcast_id VARCHAR(100),
    sentinel_trigger_id VARCHAR(100),
    
    -- Metadata
    metadata TEXT,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMP WITH TIME ZONE,
    
    -- Row version for optimistic concurrency
    row_version BYTEA
);

-- Create indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_repair_job_id ON audit_visibility_repairs(repair_job_id);
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_target_entity_id ON audit_visibility_repairs(target_entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_kore_id ON audit_visibility_repairs(kore_id);
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_uetr ON audit_visibility_repairs(uetr);
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_vault_id ON audit_visibility_repairs(vault_id);
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_bank_code ON audit_visibility_repairs(bank_code);
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_created_at ON audit_visibility_repairs(created_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_audit_visibility_repairs_idempotency_key ON audit_visibility_repairs(idempotency_key) WHERE idempotency_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_target_entity_type_id ON audit_visibility_repairs(target_entity_type, target_entity_id);
CREATE INDEX IF NOT EXISTS idx_audit_visibility_repairs_operation_type_created_at ON audit_visibility_repairs(operation_type, created_at);

-- Add comment to table
COMMENT ON TABLE audit_visibility_repairs IS 'Immutable audit trail for all visibility repair operations performed by the Universal Visibility Repair Engine v2';
