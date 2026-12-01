SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.fraud_fraud_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.fraud_fraud_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, subject_count INTEGER NOT NULL, clear BIT NOT NULL, block_review_count INTEGER NOT NULL, review_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_fraud_report_generated_at' AND object_id = OBJECT_ID(N'dbo.fraud_fraud_report'))
CREATE INDEX ix_fraud_report_generated_at ON dbo.fraud_fraud_report(generated_at DESC);
COMMIT TRANSACTION;
