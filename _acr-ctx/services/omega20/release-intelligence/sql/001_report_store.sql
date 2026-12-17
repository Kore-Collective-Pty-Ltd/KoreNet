SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.release_train_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.release_train_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, train NVARCHAR(MAX) NOT NULL, service_count INTEGER NOT NULL, all_services_ready BIT NOT NULL, blocked_count INTEGER NOT NULL, collision_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_release_train_report_generated_at' AND object_id = OBJECT_ID(N'dbo.release_train_report'))
CREATE INDEX ix_release_train_report_generated_at ON dbo.release_train_report(generated_at DESC);
COMMIT TRANSACTION;
