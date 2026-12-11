-- ISO20022-DLT-UNIFIED-SETTLEMENT-001 persistence — canonical Azure SQL/MSSQL.
--
-- The active unified-settlement API previously used PostgreSQL document tables
-- and could silently degrade the KoreLedger adapter to process memory. This
-- migration creates the MSSQL settlement-state and KoreLedger evidence stores
-- used by unified_settlement/korenet_wiring.py. It is additive and idempotent.
--
-- Rollback: these tables are new and additive. Rollback is operational, not
-- destructive: deploy the prior code version and leave the tables in place for
-- audit/evidence preservation. Do not drop settlement evidence tables as part
-- of an ordinary rollback.

SET NOCOUNT ON;
SET XACT_ABORT ON;

IF SCHEMA_ID(N'settlement') IS NULL EXEC(N'CREATE SCHEMA [settlement];');
GO

IF OBJECT_ID(N'settlement.unified_settlement_ledger', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.unified_settlement_ledger (
        entry_id    NVARCHAR(450) NOT NULL,
        payment_id  NVARCHAR(450) NOT NULL,
        payload     NVARCHAR(MAX) NOT NULL,
        created_at  DATETIME2     NOT NULL
            CONSTRAINT DF_usl_created DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_unified_settlement_ledger PRIMARY KEY (entry_id)
    );
END
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_usl_payment_created'
      AND object_id = OBJECT_ID(N'settlement.unified_settlement_ledger'))
BEGIN
    CREATE INDEX IX_usl_payment_created
        ON settlement.unified_settlement_ledger(payment_id, created_at DESC);
END
GO

IF OBJECT_ID(N'settlement.unified_settlement_idempotency', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.unified_settlement_idempotency (
        identity_hash NVARCHAR(64)   NOT NULL,
        identity_key  NVARCHAR(1024) NOT NULL,
        payment_id    NVARCHAR(450)  NOT NULL,
        created_at    DATETIME2      NOT NULL
            CONSTRAINT DF_usi_created DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_unified_settlement_idempotency PRIMARY KEY (identity_hash)
    );
END
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'IX_usi_payment'
      AND object_id = OBJECT_ID(N'settlement.unified_settlement_idempotency'))
BEGIN
    CREATE INDEX IX_usi_payment
        ON settlement.unified_settlement_idempotency(payment_id);
END
GO

IF OBJECT_ID(N'settlement.unified_settlement_state', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.unified_settlement_state (
        payment_id  NVARCHAR(450) NOT NULL,
        payload     NVARCHAR(MAX) NOT NULL,
        updated_at  DATETIME2     NOT NULL
            CONSTRAINT DF_uss_updated DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_unified_settlement_state PRIMARY KEY (payment_id)
    );
END
GO

-- One-shot CoreLedger external-dispatch boundary. payment_id is unique by
-- design: after any attempted submission, automation must not resubmit even if
-- the outcome is uncertain. UNKNOWN_OUTCOME requires authoritative bank
-- inquiry/reconciliation before any operator-created replacement instruction.
IF OBJECT_ID(N'settlement.coreledger_bank_dispatches', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.coreledger_bank_dispatches (
        dispatch_id NVARCHAR(450) NOT NULL,
        payment_id  NVARCHAR(450) NOT NULL,
        uetr        NVARCHAR(450) NULL,
        gateway     NVARCHAR(450) NOT NULL
            CONSTRAINT DF_clbd_gateway DEFAULT '',
        status      NVARCHAR(64)  NOT NULL,
        payload     NVARCHAR(MAX) NOT NULL,
        created_at  DATETIME2     NOT NULL
            CONSTRAINT DF_clbd_created DEFAULT SYSUTCDATETIME(),
        updated_at  DATETIME2     NOT NULL
            CONSTRAINT DF_clbd_updated DEFAULT SYSUTCDATETIME(),
        CONSTRAINT PK_coreledger_bank_dispatches PRIMARY KEY (dispatch_id)
    );
END
GO

IF NOT EXISTS (
    SELECT 1 FROM sys.indexes
    WHERE name = N'UX_clbd_payment'
      AND object_id = OBJECT_ID(N'settlement.coreledger_bank_dispatches'))
BEGIN
    CREATE UNIQUE INDEX UX_clbd_payment
        ON settlement.coreledger_bank_dispatches(payment_id);
END
GO
