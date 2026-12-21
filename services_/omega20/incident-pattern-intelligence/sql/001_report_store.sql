SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.incidentpattern_pattern_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.incidentpattern_pattern_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, incident_count INTEGER NOT NULL, cluster_count INTEGER NOT NULL, chronic_count INTEGER NOT NULL, failing_count INTEGER NOT NULL, all_clusters_healthy BIT NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_pattern_report_generated_at' AND object_id = OBJECT_ID(N'dbo.incidentpattern_pattern_report'))
CREATE INDEX ix_pattern_report_generated_at ON dbo.incidentpattern_pattern_report(generated_at DESC);
COMMIT TRANSACTION;
