SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.vendorspend_spend_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.vendorspend_spend_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, license_count INTEGER NOT NULL, all_licenses_healthy BIT NOT NULL, failing_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_vendorspend_report_generated_at' AND object_id = OBJECT_ID(N'dbo.vendorspend_spend_report'))
CREATE INDEX ix_vendorspend_report_generated_at ON dbo.vendorspend_spend_report(generated_at DESC);
COMMIT TRANSACTION;
