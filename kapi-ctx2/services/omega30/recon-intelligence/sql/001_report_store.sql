SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.recon_recon_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.recon_recon_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, account_count INTEGER NOT NULL, all_reconciled BIT NOT NULL, break_count INTEGER NOT NULL, unmatched_count INTEGER NOT NULL, critical_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_recon_report_generated_at' AND object_id = OBJECT_ID(N'dbo.recon_recon_report'))
CREATE INDEX ix_recon_report_generated_at ON dbo.recon_recon_report(generated_at DESC);
COMMIT TRANSACTION;
