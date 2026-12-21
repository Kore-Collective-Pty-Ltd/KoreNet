SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.lineage_lineage_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.lineage_lineage_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, asset_count INTEGER NOT NULL, edge_count INTEGER NOT NULL, orphan_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_lineage_report_generated_at' AND object_id = OBJECT_ID(N'dbo.lineage_lineage_report'))
CREATE INDEX ix_lineage_report_generated_at ON dbo.lineage_lineage_report(generated_at DESC);
COMMIT TRANSACTION;
