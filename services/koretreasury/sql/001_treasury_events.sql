SET NOCOUNT ON;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
DECLARE @lock_result int;
EXEC @lock_result = sys.sp_getapplock @Resource = N'KoreTreasurySchema001',
    @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 10000;
IF @lock_result < 0 THROW 51300, 'Treasury schema migration lock unavailable.', 1;
IF OBJECT_ID(N'dbo.treasury_events', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.treasury_events (
        aggregate_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        version int NOT NULL,
        event_id nvarchar(128) COLLATE Latin1_General_100_BIN2 NOT NULL,
        event_type nvarchar(256) NOT NULL,
        correlation_id nvarchar(128) NOT NULL,
        occurred_at datetimeoffset(7) NOT NULL,
        envelope nvarchar(max) NOT NULL,
        CONSTRAINT PK_treasury_events PRIMARY KEY (aggregate_id, version),
        CONSTRAINT UQ_treasury_event_identity UNIQUE (event_id),
        CONSTRAINT CK_treasury_event_version CHECK (version > 0),
        CONSTRAINT CK_treasury_event_json CHECK (ISJSON(envelope) = 1)
    );
END;
COMMIT TRANSACTION;