SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.slo_slo_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.slo_slo_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, slo_count INTEGER NOT NULL, overall_compliant BIT NOT NULL, error_budget_count INTEGER NOT NULL, burn_rate_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_slo_report_generated_at' AND object_id = OBJECT_ID(N'dbo.slo_slo_report'))
CREATE INDEX ix_slo_report_generated_at ON dbo.slo_slo_report(generated_at DESC);
COMMIT TRANSACTION;
