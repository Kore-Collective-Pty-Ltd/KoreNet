SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.apicontract_contract_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.apicontract_contract_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, operation_count INTEGER NOT NULL, all_compatible BIT NOT NULL, breaking_count INTEGER NOT NULL, deprecation_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_apicontract_report_generated_at' AND object_id = OBJECT_ID(N'dbo.apicontract_contract_report'))
CREATE INDEX ix_apicontract_report_generated_at ON dbo.apicontract_contract_report(generated_at DESC);
COMMIT TRANSACTION;
