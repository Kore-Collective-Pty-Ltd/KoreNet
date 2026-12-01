-- Migration: AddPayLocksXStore
-- Created: 2026-11-26
-- Description: Durable store for PayLocksX payment locks, multi-party
--   approvals, disputes and the append-only lock audit trail. Backs
--   PayLocksX.Module's PayLocksXService (IPayLocksXService). No on-chain
--   transaction hash is stored unless a real rail reports one.
-- Required by: PayLocksXService (IPayLocksXService), PayLockXController

IF OBJECT_ID(N'dbo.PayLockXLocks', N'U') IS NULL
CREATE TABLE [dbo].[PayLockXLocks] (
    [LockId] nvarchar(64) NOT NULL,
    [OwnerAddress] nvarchar(256) NOT NULL,
    [BeneficiaryAddress] nvarchar(256) NOT NULL,
    [Amount] decimal(38,18) NOT NULL,
    [Currency] nvarchar(8) NOT NULL,
    [Chain] nvarchar(32) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [CreatedAtUtc] datetimeoffset(7) NOT NULL,
    [ExpiresAtUtc] datetimeoffset(7) NOT NULL,
    [ReleasedAtUtc] datetimeoffset(7) NULL,
    [SettledAtUtc] datetimeoffset(7) NULL,
    [RequiredApprovals] int NOT NULL,
    [RequiredApproversJson] nvarchar(4000) NULL,
    [ReleaseCondition] nvarchar(2000) NULL,
    [Reference] nvarchar(500) NULL,
    [CorrelationId] nvarchar(128) NULL,
    [LinkedEscrowId] nvarchar(128) NULL,
    [TxHash] nvarchar(256) NULL,
    [CreationSignature] nvarchar(1024) NULL,
    CONSTRAINT [PK_PayLockXLocks] PRIMARY KEY ([LockId])
);

IF OBJECT_ID(N'dbo.PayLockXApprovals', N'U') IS NULL
CREATE TABLE [dbo].[PayLockXApprovals] (
    [LockId] nvarchar(64) NOT NULL,
    [ApproverAddress] nvarchar(256) NOT NULL,
    [Signature] nvarchar(1024) NOT NULL,
    [ApprovedAtUtc] datetimeoffset(7) NOT NULL,
    CONSTRAINT [PK_PayLockXApprovals] PRIMARY KEY ([LockId], [ApproverAddress])
);

IF OBJECT_ID(N'dbo.PayLockXDisputes', N'U') IS NULL
CREATE TABLE [dbo].[PayLockXDisputes] (
    [DisputeId] nvarchar(64) NOT NULL,
    [LockId] nvarchar(64) NOT NULL,
    [DisputantAddress] nvarchar(256) NOT NULL,
    [Reason] nvarchar(2000) NOT NULL,
    [Evidence] nvarchar(max) NOT NULL,
    [Status] nvarchar(32) NOT NULL,
    [RaisedAtUtc] datetimeoffset(7) NOT NULL,
    [ResolvedAtUtc] datetimeoffset(7) NULL,
    [Resolution] nvarchar(2000) NULL,
    [Outcome] nvarchar(64) NULL,
    [ArbiterAddress] nvarchar(256) NULL,
    CONSTRAINT [PK_PayLockXDisputes] PRIMARY KEY ([DisputeId])
);

IF OBJECT_ID(N'dbo.PayLockXAuditEvents', N'U') IS NULL
CREATE TABLE [dbo].[PayLockXAuditEvents] (
    [Id] bigint IDENTITY(1,1) NOT NULL,
    [LockId] nvarchar(64) NOT NULL,
    [EventType] nvarchar(64) NOT NULL,
    [Actor] nvarchar(256) NOT NULL,
    [Description] nvarchar(max) NOT NULL,
    [TimestampUtc] datetimeoffset(7) NOT NULL,
    [TxHash] nvarchar(256) NULL,
    [DetailsJson] nvarchar(max) NULL,
    CONSTRAINT [PK_PayLockXAuditEvents] PRIMARY KEY ([Id])
);

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXLocks_OwnerAddress' AND object_id = OBJECT_ID(N'dbo.PayLockXLocks'))
CREATE INDEX [IX_PayLockXLocks_OwnerAddress] ON [dbo].[PayLockXLocks] ([OwnerAddress]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXLocks_BeneficiaryAddress' AND object_id = OBJECT_ID(N'dbo.PayLockXLocks'))
CREATE INDEX [IX_PayLockXLocks_BeneficiaryAddress] ON [dbo].[PayLockXLocks] ([BeneficiaryAddress]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXLocks_StatusExpiresAtUtc' AND object_id = OBJECT_ID(N'dbo.PayLockXLocks'))
CREATE INDEX [IX_PayLockXLocks_StatusExpiresAtUtc] ON [dbo].[PayLockXLocks] ([Status], [ExpiresAtUtc]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXLocks_LinkedEscrowId' AND object_id = OBJECT_ID(N'dbo.PayLockXLocks'))
CREATE INDEX [IX_PayLockXLocks_LinkedEscrowId] ON [dbo].[PayLockXLocks] ([LinkedEscrowId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXApprovals_LockId' AND object_id = OBJECT_ID(N'dbo.PayLockXApprovals'))
CREATE INDEX [IX_PayLockXApprovals_LockId] ON [dbo].[PayLockXApprovals] ([LockId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXDisputes_LockId' AND object_id = OBJECT_ID(N'dbo.PayLockXDisputes'))
CREATE INDEX [IX_PayLockXDisputes_LockId] ON [dbo].[PayLockXDisputes] ([LockId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXDisputes_LockIdStatus' AND object_id = OBJECT_ID(N'dbo.PayLockXDisputes'))
CREATE INDEX [IX_PayLockXDisputes_LockIdStatus] ON [dbo].[PayLockXDisputes] ([LockId], [Status]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXAuditEvents_LockId' AND object_id = OBJECT_ID(N'dbo.PayLockXAuditEvents'))
CREATE INDEX [IX_PayLockXAuditEvents_LockId] ON [dbo].[PayLockXAuditEvents] ([LockId]);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_PayLockXAuditEvents_TimestampUtc' AND object_id = OBJECT_ID(N'dbo.PayLockXAuditEvents'))
CREATE INDEX [IX_PayLockXAuditEvents_TimestampUtc] ON [dbo].[PayLockXAuditEvents] ([TimestampUtc]);
