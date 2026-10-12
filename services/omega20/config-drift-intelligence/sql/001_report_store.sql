SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.config_drift_cfg_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.config_drift_cfg_report (report_id NVARCHAR(256) PRIMARY KEY, correlation_id NVARCHAR(MAX) NOT NULL, generated_at DATETIMEOFFSET(7) NOT NULL, resource_count INTEGER NOT NULL, healthy_count INTEGER NOT NULL, reconcile_stale_count INTEGER NOT NULL, drifted_count INTEGER NOT NULL, unmanaged_count INTEGER NOT NULL, worst_severity NVARCHAR(256) NOT NULL, lick_key_id NVARCHAR(MAX), report_json NVARCHAR(MAX) NOT NULL, persisted_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE());
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cfg_report_generated_at' AND object_id = OBJECT_ID(N'dbo.config_drift_cfg_report'))
CREATE INDEX ix_cfg_report_generated_at ON dbo.config_drift_cfg_report(generated_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cfg_report_worst_severity' AND object_id = OBJECT_ID(N'dbo.config_drift_cfg_report'))
CREATE INDEX ix_cfg_report_worst_severity ON dbo.config_drift_cfg_report(worst_severity);
COMMIT TRANSACTION;
