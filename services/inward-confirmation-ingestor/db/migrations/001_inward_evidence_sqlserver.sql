SET XACT_ABORT ON;
BEGIN TRANSACTION;
GO
IF SCHEMA_ID(N'settlement') IS NULL EXEC(N'CREATE SCHEMA settlement');
GO
IF OBJECT_ID(N'settlement.inward_confirmations', N'U') IS NOT NULL
   AND COL_LENGTH(N'settlement.inward_confirmations', N'content_hash') IS NULL
    THROW 51000, 'Incompatible inward_confirmations schema; reviewed data migration required', 1;
IF OBJECT_ID(N'settlement.inward_confirmations', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.inward_confirmations (
        id bigint IDENTITY PRIMARY KEY,
        tenant_id varchar(36) COLLATE Latin1_General_100_BIN2 NOT NULL,
        content_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        uetr varchar(36) COLLATE Latin1_General_100_BIN2 NOT NULL,
        source varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        bank_reference nvarchar(200) COLLATE Latin1_General_100_BIN2 NOT NULL,
        swift nvarchar(64) NULL, bank_name nvarchar(256) NULL,
        bank_role varchar(32) NOT NULL,
        amount nvarchar(max) NULL, currency nvarchar(16) NULL,
        ack_status nvarchar(64) NULL, value_date nvarchar(64) NULL,
        related_reference nvarchar(256) NULL, raw_payload_hash char(64) NULL,
        captured_at nvarchar(64) NOT NULL, evidence_ref nvarchar(max) NULL,
        raw_payload nvarchar(max) NULL,
        CONSTRAINT UQ_ici_confirmation UNIQUE (tenant_id, uetr, source, bank_reference)
    );
END;
GO
IF OBJECT_ID(N'settlement.inward_statements', N'U') IS NOT NULL
   AND COL_LENGTH(N'settlement.inward_statements', N'content_hash') IS NULL
    THROW 51000, 'Incompatible inward_statements schema; reviewed data migration required', 1;
IF OBJECT_ID(N'settlement.inward_statements', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.inward_statements (
        id bigint IDENTITY PRIMARY KEY,
        tenant_id varchar(36) COLLATE Latin1_General_100_BIN2 NOT NULL,
        content_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        statement_reference nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        account nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        source varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        statement_number nvarchar(64) COLLATE Latin1_General_100_BIN2 NULL,
        statement_number_key AS ISNULL(statement_number, N'') PERSISTED,
        sequence_number nvarchar(64) NULL,
        opening_balance nvarchar(max) NULL, opening_balance_date nvarchar(64) NULL,
        closing_balance nvarchar(max) NULL, closing_balance_date nvarchar(64) NULL,
        currency nvarchar(16) NULL, swift nvarchar(64) NULL, bank_name nvarchar(256) NULL,
        entry_count int NOT NULL CHECK (entry_count >= 0), raw_payload_hash char(64) NULL,
        captured_at nvarchar(64) NOT NULL, evidence_ref nvarchar(max) NULL,
        raw_payload nvarchar(max) NULL,
        CONSTRAINT UQ_ici_statement UNIQUE (tenant_id, source, account, statement_reference, statement_number_key),
        CONSTRAINT UQ_ici_statement_tenant UNIQUE (tenant_id, id)
    );
END;
GO
IF OBJECT_ID(N'settlement.inward_statement_entries', N'U') IS NOT NULL
   AND COL_LENGTH(N'settlement.inward_statement_entries', N'tenant_id') IS NULL
    THROW 51000, 'Incompatible inward_statement_entries schema; reviewed data migration required', 1;
IF OBJECT_ID(N'settlement.inward_statement_entries', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.inward_statement_entries (
        tenant_id varchar(36) COLLATE Latin1_General_100_BIN2 NOT NULL,
        statement_id bigint NOT NULL, line_number int NOT NULL CHECK (line_number > 0),
        value_date nvarchar(64) NULL, entry_date nvarchar(64) NULL,
        credit_debit varchar(4) NULL CHECK (credit_debit IN ('CRDT', 'DBIT')),
        is_reversal bit NOT NULL, amount nvarchar(max) NULL, currency nvarchar(16) NULL,
        transaction_type nvarchar(64) NULL, account_owner_reference nvarchar(max) NULL,
        account_servicer_reference nvarchar(max) NULL, supplementary nvarchar(max) NULL,
        narrative nvarchar(max) NULL, uetr varchar(36) NULL, account nvarchar(128) NOT NULL,
        CONSTRAINT PK_ici_entry PRIMARY KEY (tenant_id, statement_id, line_number),
        CONSTRAINT FK_ici_entry_tenant FOREIGN KEY (tenant_id, statement_id)
            REFERENCES settlement.inward_statements (tenant_id, id)
    );
END;
GO
IF OBJECT_ID(N'settlement.inward_system_acks', N'U') IS NOT NULL
   AND COL_LENGTH(N'settlement.inward_system_acks', N'content_hash') IS NULL
    THROW 51000, 'Incompatible inward_system_acks schema; reviewed data migration required', 1;
IF OBJECT_ID(N'settlement.inward_system_acks', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.inward_system_acks (
        id bigint IDENTITY PRIMARY KEY,
        tenant_id varchar(36) COLLATE Latin1_General_100_BIN2 NOT NULL,
        content_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        source varchar(16) COLLATE Latin1_General_100_BIN2 NOT NULL,
        mir nvarchar(128) COLLATE Latin1_General_100_BIN2 NULL,
        mur nvarchar(128) COLLATE Latin1_General_100_BIN2 NULL,
        mir_key AS ISNULL(mir, N'') PERSISTED,
        mur_key AS ISNULL(mur, N'') PERSISTED,
        reason_code nvarchar(64) NULL, receiver nvarchar(64) NULL, delivered bit NOT NULL,
        raw_payload_hash char(64) NULL, captured_at nvarchar(64) NOT NULL,
        evidence_ref nvarchar(max) NULL, raw_payload nvarchar(max) NULL,
        CONSTRAINT CK_ici_ack_reference CHECK (NULLIF(mir, N'') IS NOT NULL OR NULLIF(mur, N'') IS NOT NULL),
        CONSTRAINT UQ_ici_ack UNIQUE (tenant_id, source, mir_key, mur_key)
    );
END;
GO
IF OBJECT_ID(N'settlement.inward_evidence_audit', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.inward_evidence_audit (
        id bigint IDENTITY PRIMARY KEY,
        tenant_id varchar(36) COLLATE Latin1_General_100_BIN2 NOT NULL,
        evidence_kind varchar(32) NOT NULL, content_hash char(64) NOT NULL,
        correlation_id nvarchar(128) NOT NULL,
        recorded_at datetime2(7) NOT NULL DEFAULT SYSUTCDATETIME()
    );
END;
GO
CREATE OR ALTER TRIGGER settlement.ici_confirmation_immutable
ON settlement.inward_confirmations INSTEAD OF UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Inward confirmation evidence is append-only', 1;
END;
GO
CREATE OR ALTER TRIGGER settlement.ici_statement_immutable
ON settlement.inward_statements INSTEAD OF UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Inward statement evidence is append-only', 1;
END;
GO
CREATE OR ALTER TRIGGER settlement.ici_entry_immutable
ON settlement.inward_statement_entries INSTEAD OF UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Inward statement entries are append-only', 1;
END;
GO
CREATE OR ALTER TRIGGER settlement.ici_ack_immutable
ON settlement.inward_system_acks INSTEAD OF UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Inward system acknowledgement evidence is append-only', 1;
END;
GO
CREATE OR ALTER TRIGGER settlement.ici_audit_immutable
ON settlement.inward_evidence_audit INSTEAD OF UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Inward evidence audit is append-only', 1;
END;
GO
COMMIT TRANSACTION;