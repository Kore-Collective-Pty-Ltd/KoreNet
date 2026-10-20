SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.aic_incident_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.aic_incident_report (id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY, correlation_id NVARCHAR(256) NOT NULL, generated_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE(), open_count INTEGER NOT NULL, sev1_count INTEGER NOT NULL, total_value_at_risk NUMERIC(38, 2) NOT NULL DEFAULT 0, report NVARCHAR(MAX) NOT NULL, created_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE());
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_aic_incident_report_correlation' AND object_id = OBJECT_ID(N'dbo.aic_incident_report'))
CREATE INDEX ix_aic_incident_report_correlation ON dbo.aic_incident_report(correlation_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_aic_incident_report_report_gin' AND object_id = OBJECT_ID(N'dbo.aic_incident_report'))
CREATE INDEX ix_aic_incident_report_report_gin ON dbo.aic_incident_report(correlation_id) INCLUDE (report);
COMMIT TRANSACTION;
