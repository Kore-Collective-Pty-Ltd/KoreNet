SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.resilience_res2_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.resilience_res2_report (report_id NVARCHAR(256) PRIMARY KEY, correlation_id NVARCHAR(MAX) NOT NULL, generated_at DATETIMEOFFSET(7) NOT NULL, node_count INTEGER NOT NULL, healthy_count INTEGER NOT NULL, drill_stale_count INTEGER NOT NULL, high_blast_radius_count INTEGER NOT NULL, spof_count INTEGER NOT NULL, worst_severity NVARCHAR(256) NOT NULL, lick_key_id NVARCHAR(MAX), report_json NVARCHAR(MAX) NOT NULL, persisted_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE());
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_res2_report_generated_at' AND object_id = OBJECT_ID(N'dbo.resilience_res2_report'))
CREATE INDEX ix_res2_report_generated_at ON dbo.resilience_res2_report(generated_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_res2_report_worst_severity' AND object_id = OBJECT_ID(N'dbo.resilience_res2_report'))
CREATE INDEX ix_res2_report_worst_severity ON dbo.resilience_res2_report(worst_severity);
COMMIT TRANSACTION;
