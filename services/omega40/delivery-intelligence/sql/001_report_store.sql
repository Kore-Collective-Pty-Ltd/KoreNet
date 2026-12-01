SET XACT_ABORT ON;
BEGIN TRANSACTION;
IF OBJECT_ID(N'dbo.delivery_shipment_report', N'U') IS NULL
BEGIN
CREATE TABLE dbo.delivery_shipment_report (correlation_id UNIQUEIDENTIFIER PRIMARY KEY, generated_at DATETIMEOFFSET(7) NOT NULL, shipment_count INTEGER NOT NULL, delivered_count INTEGER NOT NULL, in_transit_count INTEGER NOT NULL, failed_count INTEGER NOT NULL, on_time_rate NVARCHAR(32), overdue_count INTEGER NOT NULL, all_healthy BIT NOT NULL, degraded_count INTEGER NOT NULL, failing_count INTEGER NOT NULL, breach_count INTEGER NOT NULL, proposal_count INTEGER NOT NULL, report NVARCHAR(MAX) NOT NULL, lick_signature NVARCHAR(MAX));
END;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'ix_delivery_shipment_report_generated_at' AND object_id = OBJECT_ID(N'dbo.delivery_shipment_report'))
CREATE INDEX ix_delivery_shipment_report_generated_at ON dbo.delivery_shipment_report(generated_at DESC);
COMMIT TRANSACTION;
