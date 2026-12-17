SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.surv_surv_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.surv_surv_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, participant_count INTEGER NOT NULL, clear BIT NOT NULL, alert_count INTEGER NOT NULL, monitor_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_surv_report_generated_at' AND object_id = OBJECT_ID(N'dbo.surv_surv_report'))
CREATE INDEX ix_surv_report_generated_at ON dbo.surv_surv_report(generated_at DESC);
COMMIT TRANSACTION;
