SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.reg_reg_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.reg_reg_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, obligation_count INTEGER NOT NULL, clear BIT NOT NULL, alert_count INTEGER NOT NULL, monitor_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_reg_report_generated_at' AND object_id = OBJECT_ID(N'dbo.reg_reg_report'))
CREATE INDEX ix_reg_report_generated_at ON dbo.reg_reg_report(generated_at DESC);
COMMIT TRANSACTION;
