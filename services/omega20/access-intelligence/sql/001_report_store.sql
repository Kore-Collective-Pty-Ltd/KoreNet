SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.access_access_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.access_access_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, identity_count INTEGER NOT NULL, all_identities_healthy BIT NOT NULL, failing_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_access_report_generated_at' AND object_id = OBJECT_ID(N'dbo.access_access_report'))
CREATE INDEX ix_access_report_generated_at ON dbo.access_access_report(generated_at DESC);
COMMIT TRANSACTION;
