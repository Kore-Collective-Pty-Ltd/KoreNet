SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF EXISTS (SELECT 1 FROM sys.databases WHERE database_id = DB_ID() AND delayed_durability_desc = N'FORCED')
    THROW 51000, 'Archive database must not force delayed durability.', 1;
IF SCHEMA_ID(N'railsync') IS NULL
    EXEC(N'CREATE SCHEMA railsync');
IF OBJECT_ID(N'railsync.sb_event_archive', N'U') IS NULL
BEGIN
    CREATE TABLE railsync.sb_event_archive (
        tenant_id uniqueidentifier NOT NULL,
        namespace_fqdn nvarchar(255) COLLATE Latin1_General_100_BIN2 NOT NULL,
        topic nvarchar(260) COLLATE Latin1_General_100_BIN2 NOT NULL,
        subscription nvarchar(264) COLLATE Latin1_General_100_BIN2 NOT NULL,
        sequence_number bigint NOT NULL CHECK (sequence_number >= 0),
        message_id nvarchar(max) NOT NULL,
        enqueued_time_text nvarchar(40) NOT NULL,
        enqueued_time datetimeoffset(7) NOT NULL,
        subject nvarchar(max) NOT NULL,
        correlation_id nvarchar(max) NOT NULL,
        content_type nvarchar(max) NOT NULL,
        app_props nvarchar(max) NOT NULL CHECK (ISJSON(app_props) = 1),
        body varbinary(max) NOT NULL,
        body_sha256 char(64) COLLATE Latin1_General_100_BIN2 NOT NULL,
        archived_at datetimeoffset(7) NOT NULL DEFAULT SYSDATETIMEOFFSET(),
        CONSTRAINT PK_sb_event_archive PRIMARY KEY NONCLUSTERED
            (tenant_id, namespace_fqdn, topic, subscription, sequence_number)
    );
END;
COMMIT TRANSACTION;