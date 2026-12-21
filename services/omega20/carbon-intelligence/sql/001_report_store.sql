SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.carbon_carbon_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.carbon_carbon_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, workload_count INTEGER NOT NULL, total_kg_co2e NUMERIC(24, 6) NOT NULL, total_energy_kwh NUMERIC(24, 6) NOT NULL, potential_saving_kg_co2e NUMERIC(24, 6) NOT NULL, recommendation_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_carbon_report_generated_at' AND object_id = OBJECT_ID(N'dbo.carbon_carbon_report'))
CREATE INDEX ix_carbon_report_generated_at ON dbo.carbon_carbon_report(generated_at DESC);
COMMIT TRANSACTION;
