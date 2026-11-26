SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.corridor_corridor_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.corridor_corridor_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, corridor_count INTEGER NOT NULL, all_healthy BIT NOT NULL, degraded_count INTEGER NOT NULL, failing_count INTEGER NOT NULL, breach_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_corridor_report_generated_at' AND object_id = OBJECT_ID(N'dbo.corridor_corridor_report'))
CREATE INDEX ix_corridor_report_generated_at ON dbo.corridor_corridor_report(generated_at DESC);
COMMIT TRANSACTION;
