SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF SCHEMA_ID(N'dc10_control') IS NULL EXEC(N'CREATE SCHEMA dc10_control AUTHORIZATION dbo');
IF OBJECT_ID(N'dc10_control.writer_state', N'U') IS NULL
    CREATE TABLE dc10_control.writer_state (
        domain nvarchar(64) NOT NULL PRIMARY KEY CHECK (domain IN (
            N'PAYMENT_LIFECYCLE', N'SETTLEMENT_STATE', N'LEDGER_ENTRIES', N'RECONCILIATION_STATE')),
        frozen bit NOT NULL DEFAULT 1,
        generation bigint NOT NULL DEFAULT 1 CHECK (generation > 0),
        correlation_id uniqueidentifier NULL,
        changed_at datetime2(7) NOT NULL DEFAULT SYSUTCDATETIME()
    );
INSERT INTO dc10_control.writer_state (domain)
SELECT domain FROM (VALUES (N'PAYMENT_LIFECYCLE'), (N'SETTLEMENT_STATE'),
    (N'LEDGER_ENTRIES'), (N'RECONCILIATION_STATE')) AS domains(domain)
WHERE NOT EXISTS (SELECT 1 FROM dc10_control.writer_state state WITH (UPDLOCK, HOLDLOCK)
    WHERE state.domain = domains.domain);
GO
CREATE OR ALTER TRIGGER [payments].[dc10_writer_interlock_payment_instructions]
ON [payments].[payment_instructions]
WITH EXECUTE AS OWNER
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM dc10_control.writer_state WITH (HOLDLOCK)
        WHERE domain = N'PAYMENT_LIFECYCLE' AND frozen = 0
    )
        THROW 51010, 'DC10 domain writes are frozen', 1;
END;
GO
CREATE OR ALTER TRIGGER [settlement].[dc10_writer_interlock_bank_statements]
ON [settlement].[bank_statements]
WITH EXECUTE AS OWNER
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM dc10_control.writer_state WITH (HOLDLOCK)
        WHERE domain = N'SETTLEMENT_STATE' AND frozen = 0
    )
        THROW 51010, 'DC10 domain writes are frozen', 1;
END;
GO
CREATE OR ALTER TRIGGER [settlement].[dc10_writer_interlock_bank_statement_entries]
ON [settlement].[bank_statement_entries]
WITH EXECUTE AS OWNER
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM dc10_control.writer_state WITH (HOLDLOCK)
        WHERE domain = N'SETTLEMENT_STATE' AND frozen = 0
    )
        THROW 51010, 'DC10 domain writes are frozen', 1;
END;
GO
CREATE OR ALTER TRIGGER [settlement].[dc10_writer_interlock_bank_acknowledgements]
ON [settlement].[bank_acknowledgements]
WITH EXECUTE AS OWNER
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM dc10_control.writer_state WITH (HOLDLOCK)
        WHERE domain = N'SETTLEMENT_STATE' AND frozen = 0
    )
        THROW 51010, 'DC10 domain writes are frozen', 1;
END;
GO
CREATE OR ALTER TRIGGER [settlement].[dc10_writer_interlock_settlements]
ON [settlement].[settlements]
WITH EXECUTE AS OWNER
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM dc10_control.writer_state WITH (HOLDLOCK)
        WHERE domain = N'SETTLEMENT_STATE' AND frozen = 0
    )
        THROW 51010, 'DC10 domain writes are frozen', 1;
END;
GO
CREATE OR ALTER TRIGGER [ledger].[dc10_writer_interlock_accounts]
ON [ledger].[accounts]
WITH EXECUTE AS OWNER
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM dc10_control.writer_state WITH (HOLDLOCK)
        WHERE domain = N'LEDGER_ENTRIES' AND frozen = 0
    )
        THROW 51010, 'DC10 domain writes are frozen', 1;
END;
GO
CREATE OR ALTER TRIGGER [reconciliation].[dc10_writer_interlock_breaks]
ON [reconciliation].[breaks]
WITH EXECUTE AS OWNER
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (
        SELECT 1 FROM dc10_control.writer_state WITH (HOLDLOCK)
        WHERE domain = N'RECONCILIATION_STATE' AND frozen = 0
    )
        THROW 51010, 'DC10 domain writes are frozen', 1;
END;
GO
ENABLE TRIGGER [payments].[dc10_writer_interlock_payment_instructions] ON [payments].[payment_instructions];
ENABLE TRIGGER [settlement].[dc10_writer_interlock_bank_statements] ON [settlement].[bank_statements];
ENABLE TRIGGER [settlement].[dc10_writer_interlock_bank_statement_entries] ON [settlement].[bank_statement_entries];
ENABLE TRIGGER [settlement].[dc10_writer_interlock_bank_acknowledgements] ON [settlement].[bank_acknowledgements];
ENABLE TRIGGER [settlement].[dc10_writer_interlock_settlements] ON [settlement].[settlements];
ENABLE TRIGGER [ledger].[dc10_writer_interlock_accounts] ON [ledger].[accounts];
ENABLE TRIGGER [reconciliation].[dc10_writer_interlock_breaks] ON [reconciliation].[breaks];
COMMIT TRANSACTION;