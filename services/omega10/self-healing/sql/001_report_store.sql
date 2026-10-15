SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.shi_health_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.shi_health_report (id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY, correlation_id UNIQUEIDENTIFIER NOT NULL, generated_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE(), overall_score FLOAT, overall_state NVARCHAR(MAX), unhealthy_count INTEGER, remediation_count INTEGER, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_shi_report_time' AND object_id = OBJECT_ID(N'dbo.shi_health_report'))
CREATE INDEX ix_shi_report_time ON dbo.shi_health_report(generated_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_shi_report_corr' AND object_id = OBJECT_ID(N'dbo.shi_health_report'))
CREATE INDEX ix_shi_report_corr ON dbo.shi_health_report(correlation_id);
IF OBJECT_ID(N'dbo.shi_service_health', N'U') IS NULL
BEGIN
CREATE TABLE dbo.shi_service_health (id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY, report_id BIGINT REFERENCES dbo.shi_health_report (id) ON DELETE CASCADE, service NVARCHAR(256) NOT NULL, namespace NVARCHAR(MAX), score FLOAT, state NVARCHAR(MAX), crash_looping BIT, requires_attention BIT, generated_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE());
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_shi_service' AND object_id = OBJECT_ID(N'dbo.shi_service_health'))
CREATE INDEX ix_shi_service ON dbo.shi_service_health(service, generated_at DESC);
COMMIT TRANSACTION;
