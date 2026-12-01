SET NOCOUNT ON;
SET XACT_ABORT ON;
BEGIN TRANSACTION;
DECLARE @lock_result int;
EXEC @lock_result = sys.sp_getapplock @Resource = N'KoreTreasurySchema001',
    @LockMode = N'Exclusive', @LockOwner = N'Transaction', @LockTimeout = 10000;
IF @lock_result < 0 THROW 51300, 'Treasury schema migration lock unavailable.', 1;
IF OBJECT_ID(N'dbo.treasury_events', N'U') IS NOT NULL
BEGIN
    IF EXISTS (SELECT 1 FROM dbo.treasury_events WITH (UPDLOCK, HOLDLOCK))
        THROW 51301, 'Populated treasury event history must be preserved; rollback refused.', 1;
    DROP TABLE dbo.treasury_events;
END;
COMMIT TRANSACTION;