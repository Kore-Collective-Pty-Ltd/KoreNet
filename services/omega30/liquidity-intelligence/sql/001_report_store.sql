SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.liquidity_liq_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.liquidity_liq_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, position_count INTEGER NOT NULL, clear BIT NOT NULL, breach_count INTEGER NOT NULL, at_risk_count INTEGER NOT NULL, worst_severity NVARCHAR(256) NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX), persisted_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE());
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_liq_report_generated_at' AND object_id = OBJECT_ID(N'dbo.liquidity_liq_report'))
CREATE INDEX ix_liq_report_generated_at ON dbo.liquidity_liq_report(generated_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_liq_report_worst_severity' AND object_id = OBJECT_ID(N'dbo.liquidity_liq_report'))
CREATE INDEX ix_liq_report_worst_severity ON dbo.liquidity_liq_report(worst_severity);
COMMIT TRANSACTION;
