SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.cx_journey_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.cx_journey_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, funnel_count INTEGER NOT NULL, all_healthy BIT NOT NULL, degraded_count INTEGER NOT NULL, failing_count INTEGER NOT NULL, breach_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_cx_journey_report_generated_at' AND object_id = OBJECT_ID(N'dbo.cx_journey_report'))
CREATE INDEX ix_cx_journey_report_generated_at ON dbo.cx_journey_report(generated_at DESC);
COMMIT TRANSACTION;
