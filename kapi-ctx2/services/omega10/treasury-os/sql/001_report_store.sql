SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.tos_treasury_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.tos_treasury_report (id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY, correlation_id UNIQUEIDENTIFIER NOT NULL, generated_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE(), base_currency NVARCHAR(MAX), total_available_base NUMERIC(38, 2), lcr FLOAT, lcr_compliant BIT, proposal_count INTEGER, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_tos_report_time' AND object_id = OBJECT_ID(N'dbo.tos_treasury_report'))
CREATE INDEX ix_tos_report_time ON dbo.tos_treasury_report(generated_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_tos_report_corr' AND object_id = OBJECT_ID(N'dbo.tos_treasury_report'))
CREATE INDEX ix_tos_report_corr ON dbo.tos_treasury_report(correlation_id);
COMMIT TRANSACTION;
