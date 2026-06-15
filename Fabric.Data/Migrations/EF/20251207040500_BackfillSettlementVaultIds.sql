-- 20251207040500_BackfillSettlementVaultIds.sql
-- Data migration to backfill vault_id on settlement_transactions
-- 
-- PRODUCTION STATUS: Applied manually on 2025-12-07 04:04:29 UTC
-- 
-- Purpose:
--   Links existing settlement transactions to their corresponding vaults
--   based on the customer_id field matching the vault Id.
--   Also sets reconciled_at timestamp to mark transactions as reconciled.
--
-- Affected Records (as of 2025-12-07):
--   - 3 settlement transactions linked to 'absa_sovereign' vault
--   - Transaction IDs:
--     * b958205f-5740-41b0-9274-bd84e19e5db0 (COMPLETED - Nordic Trust Alliance KB)
--     * 5533cb86-738a-4dde-a2fd-fc21239395e7 (RELEASED - Vault Release)
--     * 470c4632-8681-410c-8322-8052de74a5f3 (BROADCAST - ULL Broadcast)
--
-- This script is idempotent - safe to run multiple times

-- Backfill vault_id from customer_id where customer_id matches a vault Id
UPDATE settlement_transactions 
SET 
    vault_id = customer_id,
    reconciled_at = NOW()
WHERE vault_id IS NULL 
  AND customer_id IS NOT NULL
  AND customer_id IN (SELECT "Id" FROM "Vaults");

-- Record migration in EF history (if not already present)
INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
VALUES ('20251207040500_BackfillSettlementVaultIds', '9.0.0')
ON CONFLICT ("MigrationId") DO NOTHING;
