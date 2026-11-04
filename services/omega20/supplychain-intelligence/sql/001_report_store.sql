SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.supplychain_supplychain_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.supplychain_supplychain_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, component_count INTEGER NOT NULL, all_components_healthy BIT NOT NULL, failing_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_supplychain_report_generated_at' AND object_id = OBJECT_ID(N'dbo.supplychain_supplychain_report'))
CREATE INDEX ix_supplychain_report_generated_at ON dbo.supplychain_supplychain_report(generated_at DESC);
COMMIT TRANSACTION;
