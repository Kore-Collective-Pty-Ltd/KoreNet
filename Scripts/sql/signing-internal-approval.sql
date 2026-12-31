-- Azure SQL / Fabric. Apply before updating readers. Existing approvals remain unchanged.
IF OBJECT_ID(N'korenet.EscrowSettlements', N'U') IS NULL
    THROW 50000, 'Missing Fabric escrow settlement table', 1;
IF COL_LENGTH(N'korenet.EscrowSettlements', N'SignoffApproval') IS NULL
    ALTER TABLE [korenet].[EscrowSettlements] ADD [SignoffApproval] nvarchar(max) NULL;
