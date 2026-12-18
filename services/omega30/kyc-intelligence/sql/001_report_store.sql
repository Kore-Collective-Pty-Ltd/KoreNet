SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.kyc_kyc_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.kyc_kyc_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, case_count INTEGER NOT NULL, clear BIT NOT NULL, review_due_count INTEGER NOT NULL, review_overdue_count INTEGER NOT NULL, doc_expiring_count INTEGER NOT NULL, doc_expired_count INTEGER NOT NULL, edd_required_count INTEGER NOT NULL, worst_severity NVARCHAR(256) NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX), persisted_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE());
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_kyc_report_generated_at' AND object_id = OBJECT_ID(N'dbo.kyc_kyc_report'))
CREATE INDEX ix_kyc_report_generated_at ON dbo.kyc_kyc_report(generated_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_kyc_report_worst_severity' AND object_id = OBJECT_ID(N'dbo.kyc_kyc_report'))
CREATE INDEX ix_kyc_report_worst_severity ON dbo.kyc_kyc_report(worst_severity);
COMMIT TRANSACTION;
