-- Migration: AddAtomicSwapStore
-- Created: 2026-11-26
-- Description: Durable store for atomic-swap attempts executed through
--   IBlockchainAtomicSwapService (KoreNet.API). One row per swap: the row is
--   written EXECUTING before the governed on-chain call and updated to
--   COMPLETED / FAILED with the real transaction hash afterwards. Backs
--   AtomicSwapController GetSwap / ListActive queries.
--   No transaction hash is stored unless a real rail reports one.
-- Required by: BlockchainAtomicSwapService (IBlockchainAtomicSwapService),
--   AtomicSwapController

IF OBJECT_ID(N'dbo.AtomicSwapRecords', N'U') IS NULL
CREATE TABLE [dbo].[AtomicSwapRecords] (
    [SwapId] nvarchar(64) NOT NULL,
    [GiveAsset] nvarchar(32) NOT NULL,
    [GiveAmount] decimal(38,18) NOT NULL,
    [ReceiveAsset] nvarchar(32) NOT NULL,
    [FromAddress] nvarchar(256) NULL,
    [Network] nvarchar(64) NULL,
    [CorrelationId] nvarchar(128) NULL,
    [Status] nvarchar(32) NOT NULL,
    [TransactionHash] nvarchar(256) NULL,
    [Error] nvarchar(2000) NULL,
    [DetailsJson] nvarchar(max) NULL,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [CompletedAtUtc] datetimeoffset(7) NULL,
    CONSTRAINT [PK_AtomicSwapRecords] PRIMARY KEY ([SwapId])
);

-- Supports active-swap listing (Status + recency) and correlation lookups.
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_AtomicSwapRecords_StatusCreatedAtUtc' AND object_id = OBJECT_ID(N'dbo.AtomicSwapRecords'))
CREATE INDEX [IX_AtomicSwapRecords_StatusCreatedAtUtc] ON [dbo].[AtomicSwapRecords] ([Status], [CreatedAtUtc]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_AtomicSwapRecords_CorrelationId' AND object_id = OBJECT_ID(N'dbo.AtomicSwapRecords'))
CREATE INDEX [IX_AtomicSwapRecords_CorrelationId] ON [dbo].[AtomicSwapRecords] ([CorrelationId]);
