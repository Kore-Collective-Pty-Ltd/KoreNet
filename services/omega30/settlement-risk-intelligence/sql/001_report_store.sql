SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.setrisk_risk_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.setrisk_risk_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, obligation_count INTEGER NOT NULL, all_clear BIT NOT NULL, herstatt_count INTEGER NOT NULL, cls_gap_count INTEGER NOT NULL, at_risk_count INTEGER NOT NULL, critical_count INTEGER NOT NULL, total_herstatt_exposure NUMERIC NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_setrisk_report_generated_at' AND object_id = OBJECT_ID(N'dbo.setrisk_risk_report'))
CREATE INDEX ix_setrisk_report_generated_at ON dbo.setrisk_risk_report(generated_at DESC);
COMMIT TRANSACTION;
