SET XACT_ABORT ON;
BEGIN TRANSACTION;

IF OBJECT_ID(N'dbo.chip_event_deliveries', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.chip_event_deliveries (
        event_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        topic nvarchar(256) COLLATE Latin1_General_100_BIN2 NOT NULL,
        published_at datetimeoffset(7) NOT NULL,
        CONSTRAINT PK_chip_event_deliveries PRIMARY KEY (event_id, topic),
        CONSTRAINT FK_chip_event_deliveries_event FOREIGN KEY (event_id)
            REFERENCES dbo.chip_events (event_id)
    );
END;

COMMIT TRANSACTION;
