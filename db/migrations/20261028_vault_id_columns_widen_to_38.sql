-- 20261028_vault_id_columns_widen_to_38.sql
-- Widen all 34-char vault-id columns to varchar(38) so long perpetual/
-- sovereign vault names (e.g. CITIBANK-SOVEREIGN-PERPETUAL-20251203, 38 ch)
-- can be referenced. Idempotent — safe to re-run.

ALTER TABLE "BankAccountPairings"           ALTER COLUMN "VaultId"            TYPE varchar(38);
ALTER TABLE "CISRecords"                    ALTER COLUMN "VaultId"            TYPE varchar(38);
ALTER TABLE "ProductionUsers"               ALTER COLUMN "AssociatedVaultId"  TYPE varchar(38);
ALTER TABLE "UccFilings"                    ALTER COLUMN "VaultId"            TYPE varchar(38);
ALTER TABLE invariants.acknowledgement_events   ALTER COLUMN vault_id        TYPE varchar(38);
ALTER TABLE invariants.axiomatic_state_machines ALTER COLUMN vault_id        TYPE varchar(38);
ALTER TABLE invariants.invariant_violations     ALTER COLUMN vault_id        TYPE varchar(38);
ALTER TABLE ledger.evidence_bundles             ALTER COLUMN vault_id        TYPE varchar(38);
ALTER TABLE ledger.genesis_anchors              ALTER COLUMN vault_id        TYPE varchar(38);
