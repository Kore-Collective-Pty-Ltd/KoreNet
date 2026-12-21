-- railsync.bank_shadow_ledger schema-drift remediation
-- Aligns live table with migration of record + states actually present in data.
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bsl_ledger_state')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_ledger_state DEFAULT 'OBSERVED' FOR ledger_state;
IF NOT EXISTS (SELECT 1 FROM sys.default_constraints WHERE name='DF_bsl_recon_state')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT DF_bsl_recon_state DEFAULT 'UNRESOLVED' FOR reconciliation_state;
GO
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_direction')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_direction CHECK (direction IN ('DEBIT','CREDIT'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_ledger_state')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_ledger_state CHECK (ledger_state IN ('OBSERVED','CANONICALIZED','PUBLISHED','SYNCED','SYNC_FAILED','DEAD_LETTERED','QUARANTINED'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_recon_state')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_recon_state CHECK (reconciliation_state IN ('MATCHED','MISSING','DUPLICATE','AMOUNT_MISMATCH','CURRENCY_MISMATCH','REFERENCE_MISMATCH','STATE_MISMATCH','TIMESTAMP_EXCEPTION','UNRESOLVED','QUARANTINED'));
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_attempts')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_attempts CHECK (processing_attempts >= 0);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_seq')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_seq CHECK (sequence_number IS NULL OR sequence_number > 0);
IF NOT EXISTS (SELECT 1 FROM sys.check_constraints WHERE name='CK_bsl_canonical_json')
  ALTER TABLE railsync.bank_shadow_ledger ADD CONSTRAINT CK_bsl_canonical_json CHECK (ISJSON(canonical_payload)=1);
GO
SELECT cc.name, cc.definition FROM sys.check_constraints cc WHERE cc.parent_object_id=OBJECT_ID('railsync.bank_shadow_ledger') ORDER BY cc.name;
SELECT dc.name, dc.definition FROM sys.default_constraints dc WHERE dc.parent_object_id=OBJECT_ID('railsync.bank_shadow_ledger') ORDER BY dc.name;
