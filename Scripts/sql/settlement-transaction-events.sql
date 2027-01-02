-- fabric.settlement_transaction_events — append-only stage journal for
-- settlement_transactions metadata stamping. Applied to KoreNetProd on
-- 2026-12-31 (via korenet_svc_login, db_owner) as part of the hot-row
-- convoy remediation: writers INSERT their own rows instead of contended
-- UPDATEs on the shared row's metadata JSON.
IF NOT EXISTS (SELECT 1 FROM sys.tables t JOIN sys.schemas s ON s.schema_id = t.schema_id
               WHERE s.name = 'fabric' AND t.name = 'settlement_transaction_events')
CREATE TABLE fabric.settlement_transaction_events (
    id bigint IDENTITY(1,1) NOT NULL PRIMARY KEY CLUSTERED,
    transaction_id uniqueidentifier NOT NULL,
    event_key nvarchar(128) NOT NULL,
    actor nvarchar(128) NOT NULL,
    payload nvarchar(max) NULL,
    recorded_at datetime2(7) NOT NULL CONSTRAINT df_ste_recorded DEFAULT SYSUTCDATETIME()
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_ste_txn_key_time'
               AND object_id = OBJECT_ID('fabric.settlement_transaction_events'))
CREATE NONCLUSTERED INDEX ix_ste_txn_key_time
    ON fabric.settlement_transaction_events (transaction_id, event_key, recorded_at DESC);
GO
