SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'settlement.inward_confirmation_events', N'U') IS NULL
BEGIN
    CREATE TABLE settlement.inward_confirmation_events (
        sequence_id bigint IDENTITY PRIMARY KEY,
        tenant_id varchar(36) COLLATE Latin1_General_100_BIN2 NOT NULL,
        reporting_bank_bic varchar(11) COLLATE Latin1_General_100_BIN2 NOT NULL,
        source_key char(64) COLLATE Latin1_General_100_BIN2 NOT NULL UNIQUE,
        content_hash char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        raw_payload nvarchar(max) NOT NULL,
        event_id char(64) COLLATE Latin1_General_100_BIN2 NOT NULL UNIQUE,
        envelope nvarchar(max) NOT NULL CHECK (ISJSON(envelope) = 1)
    );
    CREATE INDEX IX_ici_bank_event_sequence ON settlement.inward_confirmation_events
        (tenant_id, reporting_bank_bic, sequence_id);
END;
GO
CREATE OR ALTER TRIGGER settlement.ici_confirmation_event_immutable
ON settlement.inward_confirmation_events INSTEAD OF UPDATE, DELETE AS
BEGIN
    THROW 51001, 'Inward confirmation events are append-only', 1;
END;
GO
COMMIT TRANSACTION;
