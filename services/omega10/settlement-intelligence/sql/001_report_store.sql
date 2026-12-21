SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.sie_intelligence_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.sie_intelligence_report (id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY, correlation_id UNIQUEIDENTIFIER NOT NULL, window NVARCHAR(256) NOT NULL, generated_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE(), mean_certainty FLOAT, at_risk_value NUMERIC(38, 2), forecast_compliance_rate FLOAT, forecast_breaches INTEGER, total_at_risk NUMERIC(38, 2), report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_report_window' AND object_id = OBJECT_ID(N'dbo.sie_intelligence_report'))
CREATE INDEX ix_report_window ON dbo.sie_intelligence_report(window, generated_at DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_report_corr' AND object_id = OBJECT_ID(N'dbo.sie_intelligence_report'))
CREATE INDEX ix_report_corr ON dbo.sie_intelligence_report(correlation_id);
IF OBJECT_ID(N'dbo.sie_certainty_score', N'U') IS NULL
BEGIN
CREATE TABLE dbo.sie_certainty_score (id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY, report_id BIGINT REFERENCES dbo.sie_intelligence_report (id) ON DELETE CASCADE, settlement_id NVARCHAR(256) NOT NULL, corridor NVARCHAR(MAX), certainty FLOAT NOT NULL, band NVARCHAR(MAX), predicted_outcome NVARCHAR(MAX), predicted_completion_minutes FLOAT, requires_attention BIT, generated_at DATETIMEOFFSET(7) NOT NULL DEFAULT GETDATE());
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_score_settlement' AND object_id = OBJECT_ID(N'dbo.sie_certainty_score'))
CREATE INDEX ix_score_settlement ON dbo.sie_certainty_score(settlement_id, generated_at DESC);
COMMIT TRANSACTION;
