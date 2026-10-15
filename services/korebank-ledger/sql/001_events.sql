SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.bankledger_events', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.bankledger_events (
        aggregate_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        version int NOT NULL CHECK (version > 0),
        event_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL UNIQUE,
        event_type nvarchar(256) NOT NULL,
        correlation_id nvarchar(128) NOT NULL,
        occurred_at datetimeoffset(7) NOT NULL,
        envelope nvarchar(max) NOT NULL CHECK (ISJSON(envelope)=1),
        slug nvarchar(64) COLLATE Latin1_General_100_BIN2 NULL,
        PRIMARY KEY (aggregate_id,version)
    );
    CREATE UNIQUE INDEX ix_bankledger_events_slug ON dbo.bankledger_events(slug) WHERE slug IS NOT NULL;
END;
COMMIT TRANSACTION;
