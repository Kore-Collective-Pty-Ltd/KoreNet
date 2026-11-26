SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.capacity_capacity_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.capacity_capacity_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, workload_count INTEGER NOT NULL, node_pool_count INTEGER NOT NULL, all_pools_healthy BIT NOT NULL, hpa_rec_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_capacity_report_generated_at' AND object_id = OBJECT_ID(N'dbo.capacity_capacity_report'))
CREATE INDEX ix_capacity_report_generated_at ON dbo.capacity_capacity_report(generated_at DESC);
COMMIT TRANSACTION;
