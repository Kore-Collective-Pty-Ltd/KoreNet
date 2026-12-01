SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.cci_collective_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.cci_collective_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, overall_confidence NUMERIC(6, 5) NOT NULL, consensus_count INTEGER NOT NULL, cluster_count INTEGER NOT NULL, route_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cci_report_generated_at' AND object_id = OBJECT_ID(N'dbo.cci_collective_report'))
CREATE INDEX ix_cci_report_generated_at ON dbo.cci_collective_report(generated_at DESC);
COMMIT TRANSACTION;
