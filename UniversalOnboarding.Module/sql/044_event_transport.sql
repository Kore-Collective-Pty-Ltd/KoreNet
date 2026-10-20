-- ==========================================================================
-- 044_event_transport.sql — §51 outbox delivery journal (audit.event_deliveries)
-- One row per transport attempt; the outbox (audit.lifecycle_events, 024)
-- records status, this journal records WHERE it went + broker reference.
-- ==========================================================================

IF NOT EXISTS (SELECT 1 FROM sys.tables t
               JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'audit' AND t.name = 'event_deliveries')
BEGIN
    CREATE TABLE audit.event_deliveries (
        delivery_id      uniqueidentifier NOT NULL
            CONSTRAINT PK_event_deliveries PRIMARY KEY DEFAULT NEWID(),
        event_id         bigint           NOT NULL,
        attempt_no       int              NOT NULL,
        transport        nvarchar(32)     NOT NULL,
        destination      nvarchar(256)    NOT NULL,
        message_id       nvarchar(128)    NULL,
        outcome          nvarchar(16)     NOT NULL
            CONSTRAINT CK_event_deliveries_outcome
            CHECK (outcome IN ('SENT', 'JOURNALED', 'FAILED')),
        error            nvarchar(1000)   NULL,
        occurred_at      datetime2        NOT NULL
            CONSTRAINT DF_event_deliveries_occurred DEFAULT SYSUTCDATETIME(),
        row_version      rowversion       NOT NULL
    );

    CREATE INDEX IX_event_deliveries_event    ON audit.event_deliveries (event_id, attempt_no);
    CREATE INDEX IX_event_deliveries_occurred ON audit.event_deliveries (occurred_at);
    CREATE INDEX IX_event_deliveries_outcome  ON audit.event_deliveries (outcome);
END
GO
