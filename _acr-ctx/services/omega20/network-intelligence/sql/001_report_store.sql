SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.network_network_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.network_network_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, path_count INTEGER NOT NULL, all_paths_healthy BIT NOT NULL, failing_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_network_report_generated_at' AND object_id = OBJECT_ID(N'dbo.network_network_report'))
CREATE INDEX ix_network_report_generated_at ON dbo.network_network_report(generated_at DESC);
COMMIT TRANSACTION;
