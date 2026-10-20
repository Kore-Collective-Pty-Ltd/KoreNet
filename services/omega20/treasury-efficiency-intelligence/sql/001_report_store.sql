SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.treasuryefficiency_efficiency_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.treasuryefficiency_efficiency_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, account_count INTEGER NOT NULL, corridor_count INTEGER NOT NULL, all_efficient BIT NOT NULL, idle_account_count INTEGER NOT NULL, underyielding_count INTEGER NOT NULL, inefficient_corridor_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_treasuryefficiency_report_generated_at' AND object_id = OBJECT_ID(N'dbo.treasuryefficiency_efficiency_report'))
CREATE INDEX ix_treasuryefficiency_report_generated_at ON dbo.treasuryefficiency_efficiency_report(generated_at DESC);
COMMIT TRANSACTION;
