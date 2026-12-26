SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF NOT EXISTS (
    SELECT 1 FROM sys.check_constraints
    WHERE parent_object_id = OBJECT_ID(N'pcf.StateRecords')
      AND name = N'CK_pcf_StateRecords_Domain'
      AND definition LIKE '%LEDGER_INBOX%'
      AND is_disabled = 0 AND is_not_trusted = 0
)
    THROW 51000, 'Apply the ledger inbox domain migration first', 1;

IF NOT EXISTS (
    SELECT 1 FROM sys.check_constraints
    WHERE parent_object_id = OBJECT_ID(N'pcf.StateRecords')
      AND name = N'CK_pcf_StateRecords_Domain'
      AND definition LIKE '%LEDGER_BALANCE_OBSERVATION%'
      AND is_disabled = 0 AND is_not_trusted = 0
)
BEGIN
    ALTER TABLE pcf.StateRecords DROP CONSTRAINT CK_pcf_StateRecords_Domain;
    ALTER TABLE pcf.StateRecords WITH CHECK ADD CONSTRAINT CK_pcf_StateRecords_Domain
    CHECK (Domain IN ('TRANSACTION_TWIN','CASE_STATE','PAYMENT_COVERAGE','FAILED_RESPONSE_INCIDENT','LEDGER_OUTBOX','LEDGER_INBOX','LEDGER_BALANCE_OBSERVATION'));
    ALTER TABLE pcf.StateRecords CHECK CONSTRAINT CK_pcf_StateRecords_Domain;
END;

COMMIT TRANSACTION;
