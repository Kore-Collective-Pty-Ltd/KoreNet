SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.asf_factory_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.asf_factory_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, overall_delivery_health NUMERIC(6, 5) NOT NULL, pipeline_count INTEGER NOT NULL, flaky_count INTEGER NOT NULL, pr_risk_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, dora_overall_band NVARCHAR(MAX), report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_asf_report_generated_at' AND object_id = OBJECT_ID(N'dbo.asf_factory_report'))
CREATE INDEX ix_asf_report_generated_at ON dbo.asf_factory_report(generated_at DESC);
COMMIT TRANSACTION;
