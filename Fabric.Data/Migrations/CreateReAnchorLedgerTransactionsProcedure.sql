-- Migration: CreateReAnchorLedgerTransactionsProcedure
-- Created: 2025-12-07
-- Description: Creates the sp_ReAnchorLedgerTransactions stored procedure for detecting and repairing ledger anomalies
-- Part of: KoreLedger Re-Anchor Procedure

-- Drop existing procedure if exists
DROP FUNCTION IF EXISTS sp_reanchor_ledger_transactions(VARCHAR, VARCHAR);

-- Create the stored procedure
CREATE OR REPLACE FUNCTION sp_reanchor_ledger_transactions(
    p_operator_id VARCHAR(100) DEFAULT 'SYSTEM',
    p_operator_name VARCHAR(255) DEFAULT 'Automated Re-Anchor Job'
)
RETURNS TABLE (
    job_id VARCHAR(100),
    total_anomalies_detected INTEGER,
    total_repairs_attempted INTEGER,
    total_repairs_successful INTEGER,
    total_repairs_failed INTEGER,
    total_already_repaired INTEGER,
    execution_time_ms BIGINT
) AS $$
DECLARE
    v_job_id VARCHAR(100);
    v_start_time TIMESTAMP;
    v_anomalies_detected INTEGER := 0;
    v_repairs_attempted INTEGER := 0;
    v_repairs_successful INTEGER := 0;
    v_repairs_failed INTEGER := 0;
    v_already_repaired INTEGER := 0;
    v_record RECORD;
    v_kore_id VARCHAR(34);
    v_vault_id VARCHAR(100);
    v_beneficiary_id VARCHAR(100);
    v_idempotency_key VARCHAR(100);
    v_error_message VARCHAR(1000);
BEGIN
    -- Generate unique job ID
    v_job_id := 'REANCHOR-' || TO_CHAR(NOW(), 'YYYYMMDD-HH24MISS') || '-' || SUBSTRING(gen_random_uuid()::TEXT, 1, 8);
    v_start_time := NOW();

    -- ============================================================
    -- STEP 1: Detect anomalies in settlement_transactions
    -- Find transactions where balance has changed but KoreID or beneficiary linkage is missing
    -- ============================================================
    
    FOR v_record IN
        SELECT 
            st.id,
            st.payment_id,
            st.vault_id,
            st.uetr,
            st.settlement_reference,
            st.amount,
            st.currency,
            st.customer_id,
            st.customer_name,
            st.bank_name,
            st.bank_swift,
            st.status,
            st.gl_posted,
            'settlement_transactions' AS source_table
        FROM settlement_transactions st
        WHERE st.gl_posted = TRUE
        AND st.status IN ('COMPLETED', 'SETTLED')
        AND NOT EXISTS (
            SELECT 1 FROM kore_id_anchors kia 
            WHERE kia.payment_id = st.payment_id 
            OR kia.uetr = st.uetr
            OR kia.settlement_reference = st.settlement_reference
        )
    LOOP
        v_anomalies_detected := v_anomalies_detected + 1;
        v_repairs_attempted := v_repairs_attempted + 1;
        v_idempotency_key := 'REANCHOR-ST-' || v_record.id::TEXT;
        
        -- Check if already repaired
        IF EXISTS (SELECT 1 FROM audit_ledger_reanchor WHERE idempotency_key = v_idempotency_key AND success = TRUE) THEN
            v_already_repaired := v_already_repaired + 1;
            CONTINUE;
        END IF;
        
        BEGIN
            -- Step 2: Map external identifier to KoreID
            -- Try to find existing KoreID from various sources
            SELECT kore_id INTO v_kore_id
            FROM kore_id_anchors
            WHERE uetr = v_record.uetr
            OR payment_id = v_record.payment_id
            LIMIT 1;
            
            -- If no KoreID found, try to find from vault records
            IF v_kore_id IS NULL AND v_record.vault_id IS NOT NULL THEN
                SELECT kr.kore_id INTO v_kore_id
                FROM "KoreGuidRegistry" kr
                WHERE kr."DisplayId" LIKE '%' || SUBSTRING(v_record.vault_id, 1, 8) || '%'
                LIMIT 1;
            END IF;
            
            -- Step 3: Map KoreID to Vault and LedgerAccount
            IF v_record.vault_id IS NOT NULL THEN
                v_vault_id := v_record.vault_id;
            ELSE
                -- Try to find vault from bank account pairings
                SELECT bap."VaultId" INTO v_vault_id
                FROM "BankAccountPairings" bap
                WHERE bap."SwiftCode" = v_record.bank_swift
                OR bap."BankName" = v_record.bank_name
                LIMIT 1;
            END IF;
            
            -- Step 4: Find or create beneficiary
            IF v_record.customer_id IS NOT NULL THEN
                SELECT b.beneficiary_id INTO v_beneficiary_id
                FROM beneficiaries b
                WHERE b.beneficiary_id = v_record.customer_id
                OR b.beneficiary_name = v_record.customer_name
                LIMIT 1;
                
                -- Create beneficiary if not exists
                IF v_beneficiary_id IS NULL AND v_record.customer_name IS NOT NULL THEN
                    v_beneficiary_id := 'BEN-' || SUBSTRING(gen_random_uuid()::TEXT, 1, 12);
                    
                    INSERT INTO beneficiaries (
                        beneficiary_id,
                        beneficiary_name,
                        beneficiary_type,
                        bank_name,
                        swift_code,
                        kore_id,
                        vault_id,
                        created_at
                    ) VALUES (
                        v_beneficiary_id,
                        v_record.customer_name,
                        'CORPORATE',
                        v_record.bank_name,
                        v_record.bank_swift,
                        v_kore_id,
                        v_vault_id,
                        NOW()
                    );
                END IF;
            END IF;
            
            -- Step 5: Insert into kore_id_anchors (backfill missing anchors)
            INSERT INTO kore_id_anchors (
                kore_id,
                vault_id,
                ledger_account_id,
                beneficiary_id,
                uetr,
                payment_id,
                settlement_reference,
                anchor_type,
                anchor_status,
                amount,
                currency,
                source_system,
                source_transaction_id,
                is_reanchored,
                reanchor_job_id,
                reanchored_at,
                created_at
            ) VALUES (
                COALESCE(v_kore_id, 'PENDING-' || SUBSTRING(gen_random_uuid()::TEXT, 1, 20)),
                v_vault_id,
                v_vault_id, -- Using vault_id as ledger_account_id for now
                v_beneficiary_id,
                v_record.uetr,
                v_record.payment_id,
                v_record.settlement_reference,
                'SETTLEMENT',
                CASE WHEN v_kore_id IS NOT NULL THEN 'ACTIVE' ELSE 'PENDING' END,
                v_record.amount,
                v_record.currency,
                'settlement_transactions',
                v_record.id::TEXT,
                TRUE,
                v_job_id,
                NOW(),
                NOW()
            );
            
            -- Log successful repair
            INSERT INTO audit_ledger_reanchor (
                reanchor_job_id,
                operation_type,
                source_table,
                source_record_id,
                kore_id,
                vault_id,
                beneficiary_id,
                uetr,
                amount,
                currency,
                anomaly_type,
                anomaly_description,
                repair_action,
                repair_details,
                affected_rows,
                new_kore_id,
                new_vault_id,
                new_beneficiary_id,
                operator_id,
                operator_name,
                is_idempotent,
                idempotency_key,
                success,
                created_at,
                completed_at
            ) VALUES (
                v_job_id,
                'BACKFILL_ANCHOR',
                'settlement_transactions',
                v_record.id::TEXT,
                v_kore_id,
                v_vault_id,
                v_beneficiary_id,
                v_record.uetr,
                v_record.amount,
                v_record.currency,
                CASE 
                    WHEN v_kore_id IS NULL THEN 'MISSING_KOREID'
                    WHEN v_beneficiary_id IS NULL THEN 'MISSING_BENEFICIARY'
                    ELSE 'MISSING_VAULT_LINKAGE'
                END,
                'Posted transaction missing anchor linkage',
                'INSERT_ANCHOR',
                'Created new anchor record for settlement transaction',
                1,
                v_kore_id,
                v_vault_id,
                v_beneficiary_id,
                p_operator_id,
                p_operator_name,
                TRUE,
                v_idempotency_key,
                TRUE,
                NOW(),
                NOW()
            );
            
            v_repairs_successful := v_repairs_successful + 1;
            
        EXCEPTION WHEN OTHERS THEN
            v_error_message := SQLERRM;
            v_repairs_failed := v_repairs_failed + 1;
            
            -- Log failed repair
            INSERT INTO audit_ledger_reanchor (
                reanchor_job_id,
                operation_type,
                source_table,
                source_record_id,
                uetr,
                amount,
                currency,
                anomaly_type,
                anomaly_description,
                repair_action,
                affected_rows,
                operator_id,
                operator_name,
                is_idempotent,
                idempotency_key,
                success,
                error_message,
                created_at
            ) VALUES (
                v_job_id,
                'BACKFILL_ANCHOR',
                'settlement_transactions',
                v_record.id::TEXT,
                v_record.uetr,
                v_record.amount,
                v_record.currency,
                'MISSING_KOREID',
                'Posted transaction missing anchor linkage',
                'INSERT_ANCHOR',
                0,
                p_operator_id,
                p_operator_name,
                TRUE,
                v_idempotency_key,
                FALSE,
                v_error_message,
                NOW()
            );
        END;
    END LOOP;

    -- ============================================================
    -- STEP 2: Detect anomalies in StagedTransactions
    -- Find committed transactions without proper anchoring
    -- ============================================================
    
    FOR v_record IN
        SELECT 
            st."Id" AS id,
            st."VaultId" AS vault_id,
            st."Type" AS transaction_type,
            st."Amount" AS amount,
            st."Currency" AS currency,
            st."State" AS state,
            st."PreparedAt" AS prepared_at,
            st."MetadataJson" AS metadata,
            'StagedTransactions' AS source_table
        FROM "StagedTransactions" st
        WHERE st."State" = 1 -- Committed
        AND NOT EXISTS (
            SELECT 1 FROM kore_id_anchors kia 
            WHERE kia.source_transaction_id = st."Id"::TEXT
            AND kia.source_system = 'StagedTransactions'
        )
    LOOP
        v_anomalies_detected := v_anomalies_detected + 1;
        v_repairs_attempted := v_repairs_attempted + 1;
        v_idempotency_key := 'REANCHOR-STAGED-' || v_record.id::TEXT;
        
        -- Check if already repaired
        IF EXISTS (SELECT 1 FROM audit_ledger_reanchor WHERE idempotency_key = v_idempotency_key AND success = TRUE) THEN
            v_already_repaired := v_already_repaired + 1;
            CONTINUE;
        END IF;
        
        BEGIN
            v_vault_id := v_record.vault_id;
            
            -- Try to find KoreID from vault
            SELECT kr."DisplayId" INTO v_kore_id
            FROM "KoreGuidRegistry" kr
            WHERE kr."DisplayId" LIKE '%' || SUBSTRING(v_vault_id, 1, 8) || '%'
            LIMIT 1;
            
            -- Insert anchor record
            INSERT INTO kore_id_anchors (
                kore_id,
                vault_id,
                ledger_account_id,
                anchor_type,
                anchor_status,
                amount,
                currency,
                source_system,
                source_transaction_id,
                is_reanchored,
                reanchor_job_id,
                reanchored_at,
                created_at
            ) VALUES (
                COALESCE(v_kore_id, 'PENDING-' || SUBSTRING(gen_random_uuid()::TEXT, 1, 20)),
                v_vault_id,
                v_vault_id,
                UPPER(v_record.transaction_type),
                CASE WHEN v_kore_id IS NOT NULL THEN 'ACTIVE' ELSE 'PENDING' END,
                v_record.amount,
                v_record.currency,
                'StagedTransactions',
                v_record.id::TEXT,
                TRUE,
                v_job_id,
                NOW(),
                NOW()
            );
            
            -- Log successful repair
            INSERT INTO audit_ledger_reanchor (
                reanchor_job_id,
                operation_type,
                source_table,
                source_record_id,
                kore_id,
                vault_id,
                amount,
                currency,
                anomaly_type,
                anomaly_description,
                repair_action,
                repair_details,
                affected_rows,
                new_kore_id,
                new_vault_id,
                operator_id,
                operator_name,
                is_idempotent,
                idempotency_key,
                success,
                created_at,
                completed_at
            ) VALUES (
                v_job_id,
                'BACKFILL_ANCHOR',
                'StagedTransactions',
                v_record.id::TEXT,
                v_kore_id,
                v_vault_id,
                v_record.amount,
                v_record.currency,
                'MISSING_KOREID',
                'Committed staged transaction missing anchor linkage',
                'INSERT_ANCHOR',
                'Created new anchor record for staged transaction',
                1,
                v_kore_id,
                v_vault_id,
                p_operator_id,
                p_operator_name,
                TRUE,
                v_idempotency_key,
                TRUE,
                NOW(),
                NOW()
            );
            
            v_repairs_successful := v_repairs_successful + 1;
            
        EXCEPTION WHEN OTHERS THEN
            v_error_message := SQLERRM;
            v_repairs_failed := v_repairs_failed + 1;
            
            INSERT INTO audit_ledger_reanchor (
                reanchor_job_id,
                operation_type,
                source_table,
                source_record_id,
                vault_id,
                amount,
                currency,
                anomaly_type,
                anomaly_description,
                repair_action,
                affected_rows,
                operator_id,
                operator_name,
                is_idempotent,
                idempotency_key,
                success,
                error_message,
                created_at
            ) VALUES (
                v_job_id,
                'BACKFILL_ANCHOR',
                'StagedTransactions',
                v_record.id::TEXT,
                v_vault_id,
                v_record.amount,
                v_record.currency,
                'MISSING_KOREID',
                'Committed staged transaction missing anchor linkage',
                'INSERT_ANCHOR',
                0,
                p_operator_id,
                p_operator_name,
                TRUE,
                v_idempotency_key,
                FALSE,
                v_error_message,
                NOW()
            );
        END;
    END LOOP;

    -- ============================================================
    -- STEP 3: Detect orphaned anchors (anchors without valid transactions)
    -- ============================================================
    
    FOR v_record IN
        SELECT 
            kia.id,
            kia.kore_id,
            kia.vault_id,
            kia.payment_id,
            kia.uetr,
            kia.source_system,
            kia.source_transaction_id,
            kia.anchor_status
        FROM kore_id_anchors kia
        WHERE kia.anchor_status = 'ACTIVE'
        AND kia.source_system = 'settlement_transactions'
        AND NOT EXISTS (
            SELECT 1 FROM settlement_transactions st
            WHERE st.id::TEXT = kia.source_transaction_id
        )
    LOOP
        v_anomalies_detected := v_anomalies_detected + 1;
        v_repairs_attempted := v_repairs_attempted + 1;
        v_idempotency_key := 'REANCHOR-ORPHAN-' || v_record.id::TEXT;
        
        IF EXISTS (SELECT 1 FROM audit_ledger_reanchor WHERE idempotency_key = v_idempotency_key AND success = TRUE) THEN
            v_already_repaired := v_already_repaired + 1;
            CONTINUE;
        END IF;
        
        BEGIN
            -- Mark anchor as orphaned
            UPDATE kore_id_anchors
            SET anchor_status = 'ORPHANED',
                updated_at = NOW()
            WHERE id = v_record.id;
            
            INSERT INTO audit_ledger_reanchor (
                reanchor_job_id,
                operation_type,
                source_table,
                source_record_id,
                kore_id,
                vault_id,
                uetr,
                anomaly_type,
                anomaly_description,
                repair_action,
                repair_details,
                affected_rows,
                operator_id,
                operator_name,
                is_idempotent,
                idempotency_key,
                success,
                created_at,
                completed_at
            ) VALUES (
                v_job_id,
                'UPDATE_LINKAGE',
                'kore_id_anchors',
                v_record.id::TEXT,
                v_record.kore_id,
                v_record.vault_id,
                v_record.uetr,
                'ORPHANED_TRANSACTION',
                'Anchor references non-existent source transaction',
                'MARK_ORPHANED',
                'Updated anchor status to ORPHANED',
                1,
                p_operator_id,
                p_operator_name,
                TRUE,
                v_idempotency_key,
                TRUE,
                NOW(),
                NOW()
            );
            
            v_repairs_successful := v_repairs_successful + 1;
            
        EXCEPTION WHEN OTHERS THEN
            v_error_message := SQLERRM;
            v_repairs_failed := v_repairs_failed + 1;
            
            INSERT INTO audit_ledger_reanchor (
                reanchor_job_id,
                operation_type,
                source_table,
                source_record_id,
                kore_id,
                anomaly_type,
                repair_action,
                affected_rows,
                operator_id,
                operator_name,
                is_idempotent,
                idempotency_key,
                success,
                error_message,
                created_at
            ) VALUES (
                v_job_id,
                'UPDATE_LINKAGE',
                'kore_id_anchors',
                v_record.id::TEXT,
                v_record.kore_id,
                'ORPHANED_TRANSACTION',
                'MARK_ORPHANED',
                0,
                p_operator_id,
                p_operator_name,
                TRUE,
                v_idempotency_key,
                FALSE,
                v_error_message,
                NOW()
            );
        END;
    END LOOP;

    -- Return summary
    RETURN QUERY SELECT 
        v_job_id,
        v_anomalies_detected,
        v_repairs_attempted,
        v_repairs_successful,
        v_repairs_failed,
        v_already_repaired,
        EXTRACT(EPOCH FROM (NOW() - v_start_time))::BIGINT * 1000;
END;
$$ LANGUAGE plpgsql;

-- Add comment to function
COMMENT ON FUNCTION sp_reanchor_ledger_transactions(VARCHAR, VARCHAR) IS 
'KoreLedger Re-Anchor Procedure: Detects and repairs transactions missing KoreID, Vault, or Beneficiary linkage. 
Logs all repairs to audit_ledger_reanchor for compliance. Idempotent - safe to run multiple times.';

-- Grant execute permission
GRANT EXECUTE ON FUNCTION sp_reanchor_ledger_transactions(VARCHAR, VARCHAR) TO PUBLIC;
