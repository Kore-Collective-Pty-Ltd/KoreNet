SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF OBJECT_ID(N'dbo.chip_events', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.chip_events (
        aggregate_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        version int NOT NULL,
        event_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        event_type nvarchar(256) NOT NULL,
        correlation_id nvarchar(256) NOT NULL,
        occurred_at datetimeoffset(7) NOT NULL,
        envelope nvarchar(max) NOT NULL,
        CONSTRAINT PK_chip_events PRIMARY KEY (aggregate_id, version),
        CONSTRAINT UQ_chip_events_event_id UNIQUE (event_id),
        CONSTRAINT CK_chip_events_version CHECK (version > 0),
        CONSTRAINT CK_chip_events_envelope CHECK (ISJSON(envelope) = 1)
    );
END;

COMMIT TRANSACTION;
