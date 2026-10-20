SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.acm_compliance_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.acm_compliance_report (id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY, correlation_id UNIQUEIDENTIFIER NOT NULL, generated_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE(), overall_risk NVARCHAR(256), screening_hits INTEGER, kyc_flagged INTEGER, monitoring_alerts INTEGER, overdue_obligations INTEGER, proposal_count INTEGER, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_acm_report_time' AND object_id = OBJECT_ID(N'dbo.acm_compliance_report'))
CREATE INDEX ix_acm_report_time ON dbo.acm_compliance_report(generated_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_acm_report_corr' AND object_id = OBJECT_ID(N'dbo.acm_compliance_report'))
CREATE INDEX ix_acm_report_corr ON dbo.acm_compliance_report(correlation_id);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_acm_report_risk' AND object_id = OBJECT_ID(N'dbo.acm_compliance_report'))
CREATE INDEX ix_acm_report_risk ON dbo.acm_compliance_report(overall_risk, generated_at DESC);
COMMIT TRANSACTION;
