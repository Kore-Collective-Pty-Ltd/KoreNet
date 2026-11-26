SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.sanc_sanc_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.sanc_sanc_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, party_count INTEGER NOT NULL, clear BIT NOT NULL, hit_count INTEGER NOT NULL, review_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_sanc_report_generated_at' AND object_id = OBJECT_ID(N'dbo.sanc_sanc_report'))
CREATE INDEX ix_sanc_report_generated_at ON dbo.sanc_sanc_report(generated_at DESC);
COMMIT TRANSACTION;
