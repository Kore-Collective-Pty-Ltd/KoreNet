SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.aml_aml_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.aml_aml_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, subject_count INTEGER NOT NULL, clear BIT NOT NULL, alert_count INTEGER NOT NULL, monitor_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_aml_report_generated_at' AND object_id = OBJECT_ID(N'dbo.aml_aml_report'))
CREATE INDEX ix_aml_report_generated_at ON dbo.aml_aml_report(generated_at DESC);
COMMIT TRANSACTION;
