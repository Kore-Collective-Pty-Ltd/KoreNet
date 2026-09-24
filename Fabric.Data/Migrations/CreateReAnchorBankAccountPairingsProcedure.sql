-- Migration: Create sp_reanchor_bank_account_pairings stored procedure
-- Description: Re-anchors BankAccountPairings to KoreIDs. Creates anchor records for all active bank account pairings that are not yet anchored.
-- Created: 2024-12-07

-- Drop existing function if exists
DROP FUNCTION IF EXISTS sp_reanchor_bank_account_pairings(VARCHAR, VARCHAR);

-- Create the stored procedure
CREATE OR REPLACE FUNCTION sp_reanchor_bank_account_pairings(
    p_operator_id VARCHAR(100) DEFAULT 'SYSTEM',
    p_operator_name VARCHAR(255) DEFAULT 'Automated Re-Anchor Job'
)
RETURNS TABLE (
    job_id VARCHAR(100),
    total_pairings_found INTEGER,
    total_anchors_created INTEGER,
    total_already_anchored INTEGER,
    execution_time_ms BIGINT
)
LANGUAGE plpgsql
AS $func$
DECLARE
    v_job_id VARCHAR(100);
    v_start_time TIMESTAMP;
    v_pairing RECORD;
    v_total_found INTEGER := 0;
    v_total_created INTEGER := 0;
    v_total_existing INTEGER := 0;
    v_kore_id VARCHAR(34);
    v_idempotency_key VARCHAR(255);
BEGIN
    v_job_id := 'REANCHOR-BAP-' || TO_CHAR(NOW(), 'YYYYMMDD-HH24MISS') || '-' || SUBSTRING(MD5(RANDOM()::TEXT), 1, 8);
    v_start_time := NOW();
    
    -- Process each BankAccountPairing that doesn't have an anchor
    FOR v_pairing IN 
        SELECT 
            bap."Id",
            bap."VaultId",
            bap."BankName",
            bap."SwiftCode",
            bap."AccountNumber",
            bap."IBAN",
            bap."IsActive",
            bap."CreatedAt"
        FROM "BankAccountPairings" bap
        WHERE bap."IsActive" = TRUE
    LOOP
        v_total_found := v_total_found + 1;
        v_idempotency_key := 'BAP-' || v_pairing."Id";
        
        -- Check if already anchored
        IF EXISTS (SELECT 1 FROM kore_id_anchors WHERE source_transaction_id = v_pairing."Id" AND source_system = 'BankAccountPairings') THEN
            v_total_existing := v_total_existing + 1;
            CONTINUE;
        END IF;
        
        -- Generate KoreID from VaultId (use existing VaultId as the KoreID base)
        v_kore_id := v_pairing."VaultId";
        
        -- Create anchor record
        INSERT INTO kore_id_anchors (
            id, kore_id, vault_id, ledger_account_id, beneficiary_id,
            anchor_type, anchor_status, source_system, source_transaction_id,
            is_reanchored, reanchor_job_id, reanchored_at, metadata, created_at
        ) VALUES (
            gen_random_uuid(),
            v_kore_id,
            v_pairing."VaultId",
            v_pairing."AccountNumber",
            NULL,
            'BANK_PAIRING',
            'ACTIVE',
            'BankAccountPairings',
            v_pairing."Id",
            TRUE,
            v_job_id,
            NOW(),
            jsonb_build_object(
                'bank_name', v_pairing."BankName",
                'swift_code', v_pairing."SwiftCode",
                'account_number', v_pairing."AccountNumber",
                'iban', v_pairing."IBAN",
                'original_created_at', v_pairing."CreatedAt"
            )::TEXT,
            NOW()
        );
        
        -- Log the anchor creation with required anomaly_type
        INSERT INTO audit_ledger_reanchor (
            id, reanchor_job_id, operation_type, source_table, source_record_id,
            kore_id, vault_id, ledger_account_id, anomaly_type, anomaly_description,
            repair_action, repair_details, affected_rows, operator_id, operator_name, 
            is_idempotent, idempotency_key, was_already_repaired, success, created_at
        ) VALUES (
            gen_random_uuid(),
            v_job_id,
            'BACKFILL_ANCHOR',
            'BankAccountPairings',
            v_pairing."Id",
            v_kore_id,
            v_pairing."VaultId",
            v_pairing."AccountNumber",
            'MISSING_KOREID',
            'Bank account pairing was not anchored to KoreID',
            'Created anchor for bank account pairing',
            jsonb_build_object('bank_name', v_pairing."BankName", 'swift_code', v_pairing."SwiftCode")::TEXT,
            1,
            p_operator_id,
            p_operator_name,
            TRUE,
            v_idempotency_key,
            FALSE,
            TRUE,
            NOW()
        );
        
        v_total_created := v_total_created + 1;
    END LOOP;
    
    RETURN QUERY SELECT 
        v_job_id,
        v_total_found,
        v_total_created,
        v_total_existing,
        EXTRACT(MILLISECONDS FROM (NOW() - v_start_time))::BIGINT;
END;
$func$;

-- Add function comment
COMMENT ON FUNCTION sp_reanchor_bank_account_pairings IS 'Re-anchors BankAccountPairings to KoreIDs. Creates anchor records for all active bank account pairings that are not yet anchored. Idempotent - safe to run multiple times.';

-- Grant execute permission
GRANT EXECUTE ON FUNCTION sp_reanchor_bank_account_pairings TO PUBLIC;
