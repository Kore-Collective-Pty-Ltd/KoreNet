SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.pom_planetary_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.pom_planetary_report (id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY, correlation_id NVARCHAR(256) NOT NULL, generated_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE(), overall_health FLOAT NOT NULL, overall_status NVARCHAR(MAX) NOT NULL, region_count INTEGER NOT NULL, service_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, created_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE());
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_pom_planetary_report_correlation' AND object_id = OBJECT_ID(N'dbo.pom_planetary_report'))
CREATE INDEX ix_pom_planetary_report_correlation ON dbo.pom_planetary_report(correlation_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_pom_planetary_report_report_gin' AND object_id = OBJECT_ID(N'dbo.pom_planetary_report'))
CREATE INDEX ix_pom_planetary_report_report_gin ON dbo.pom_planetary_report(correlation_id) INCLUDE (report);
COMMIT TRANSACTION;
