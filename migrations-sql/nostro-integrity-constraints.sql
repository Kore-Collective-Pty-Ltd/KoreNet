-- G-P0-006: database-layer integrity for fabric.nostro_accounts.
--
-- Write-time validation exists in Fabric.Data (NostroAccountIntegrity via
-- NostroRepository.CreateAsync/UpdateAsync), but several bypass writers use
-- raw SQL (Tools/seed_nostro_and_payments.py, Scripts/omega777_*.js,
-- allocate_all_pairs_and_generate_bank_statements.py,
-- Scripts/activate_smbc_cross_nostros.py) and skip EF validation entirely.
-- These constraints enforce the same rules at the store so no writer can
-- bypass them.
--
-- Both constraints are added NOT VALID: the ~408 pre-existing placeholder
-- rows (WF-SPV-* account numbers, is_reconciled=true without statement
-- evidence) violate them and must be quarantined by the gated data-repair
-- runbook BEFORE the constraints can be validated. NOT VALID still rejects
-- every NEW or UPDATED row that violates the rule, which is the control
-- that matters going forward.
--
-- Idempotent: safe to re-run; constraint creation is guarded by
-- pg_constraint lookup.

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'CK_nostro_accounts_account_number_bank_issued'
          AND conrelid = 'fabric.nostro_accounts'::regclass
    ) THEN
        -- Bank-issued account numbers are 4-34 digits (IBAN-ish lengths).
        -- Rejects WF-SPV-... balance-encoding placeholders and free text.
        ALTER TABLE fabric.nostro_accounts
            ADD CONSTRAINT CK_nostro_accounts_account_number_bank_issued
            CHECK (account_number ~ '^[0-9]{4,34}$') NOT VALID;
    END IF;
END $$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint
        WHERE conname = 'CK_nostro_accounts_reconciled_requires_evidence'
          AND conrelid = 'fabric.nostro_accounts'::regclass
    ) THEN
        -- is_reconciled may only be true when a reconciliation timestamp
        -- exists. The full rule (bank statement line reference) is enforced
        -- by MarkReconciledAsync + AutonomyLatch in the repository layer;
        -- this constraint is the floor that stops flag-without-evidence.
        ALTER TABLE fabric.nostro_accounts
            ADD CONSTRAINT CK_nostro_accounts_reconciled_requires_evidence
            CHECK (is_reconciled = false OR last_reconciliation_date IS NOT NULL) NOT VALID;
    END IF;
END $$;
