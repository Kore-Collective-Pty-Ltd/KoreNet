SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.fin_finops_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.fin_finops_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, reporting_currency NVARCHAR(MAX) NOT NULL, total_monthly_cost NUMERIC(20, 2) NOT NULL, potential_monthly_savings NUMERIC(20, 2) NOT NULL, rightsizing_count INTEGER NOT NULL, idle_count INTEGER NOT NULL, anomaly_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_fin_report_generated_at' AND object_id = OBJECT_ID(N'dbo.fin_finops_report'))
CREATE INDEX ix_fin_report_generated_at ON dbo.fin_finops_report(generated_at DESC);
COMMIT TRANSACTION;
