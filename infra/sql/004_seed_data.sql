-- KoreNet Authoritative SQL Data Model - Seed Data
-- Azure SQL Compatible
-- Version: 7.7.7
-- Purpose: Minimal seed data for initial system setup

-- ============================================================================
-- SEED: Genesis Anchor - System Genesis Record
-- ============================================================================
INSERT INTO ledger.GenesisAnchors (
    Id,
    AnchorId,
    AnchorType,
    AnchorHash,
    PreviousAnchorHash,
    GenesisTimestamp,
    GenesisBlock,
    GenesisSequence,
    SignatureAlgorithm,
    Signature,
    SignerIdentity,
    SignerPublicKeyHash,
    PayloadType,
    PayloadHash,
    PayloadJson,
    CreatedBy
)
VALUES (
    '00000000-0000-0000-0000-000000000001',
    'GENESIS-ANCHOR-001',
    'GENESIS',
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', -- SHA256 of empty string (genesis)
    NULL, -- No previous anchor for genesis
    SYSUTCDATETIME(),
    0,
    1,
    'SHA256',
    'GENESIS_SIGNATURE_PLACEHOLDER_TO_BE_REPLACED_WITH_ACTUAL_SIGNATURE',
    'KORENET_SYSTEM',
    'KORENET_SYSTEM_PUBLIC_KEY_HASH',
    'SYSTEM_GENESIS',
    'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855',
    '{"type": "SYSTEM_GENESIS", "version": "7.7.7", "description": "KoreNet Authoritative Ledger Genesis"}',
    'SYSTEM'
);

-- ============================================================================
-- SEED: Core Ledger Accounts
-- ============================================================================

-- Treasury Master Account
INSERT INTO ledger.LedgerAccounts (
    Id,
    AccountId,
    AccountType,
    AccountName,
    AccountStatus,
    AccountClass,
    CurrencyCode,
    OwnerType,
    OwnerId,
    OwnerName,
    KycStatus,
    AmlStatus,
    CreatedBy
)
VALUES (
    '00000000-0000-0000-0000-000000000010',
    'TREASURY-MASTER-USD',
    'ASSET',
    'KoreNet Treasury Master Account (USD)',
    'ACTIVE',
    'TREASURY',
    'USD',
    'SYSTEM',
    'KORENET_TREASURY',
    'KoreNet Treasury',
    'VERIFIED',
    'CLEARED',
    'SYSTEM'
);

-- Settlement Account
INSERT INTO ledger.LedgerAccounts (
    Id,
    AccountId,
    AccountType,
    AccountName,
    AccountStatus,
    AccountClass,
    CurrencyCode,
    OwnerType,
    OwnerId,
    OwnerName,
    KycStatus,
    AmlStatus,
    CreatedBy
)
VALUES (
    '00000000-0000-0000-0000-000000000011',
    'SETTLEMENT-MASTER-USD',
    'LIABILITY',
    'KoreNet Settlement Master Account (USD)',
    'ACTIVE',
    'SETTLEMENT',
    'USD',
    'SYSTEM',
    'KORENET_SETTLEMENT',
    'KoreNet Settlement',
    'VERIFIED',
    'CLEARED',
    'SYSTEM'
);

-- Suspense Account
INSERT INTO ledger.LedgerAccounts (
    Id,
    AccountId,
    AccountType,
    AccountName,
    AccountStatus,
    AccountClass,
    CurrencyCode,
    OwnerType,
    OwnerId,
    OwnerName,
    KycStatus,
    AmlStatus,
    CreatedBy
)
VALUES (
    '00000000-0000-0000-0000-000000000012',
    'SUSPENSE-MASTER-USD',
    'SUSPENSE',
    'KoreNet Suspense Account (USD)',
    'ACTIVE',
    'SUSPENSE',
    'USD',
    'SYSTEM',
    'KORENET_SUSPENSE',
    'KoreNet Suspense',
    'VERIFIED',
    'CLEARED',
    'SYSTEM'
);

-- Fee Collection Account
INSERT INTO ledger.LedgerAccounts (
    Id,
    AccountId,
    AccountType,
    AccountName,
    AccountStatus,
    AccountClass,
    CurrencyCode,
    OwnerType,
    OwnerId,
    OwnerName,
    KycStatus,
    AmlStatus,
    CreatedBy
)
VALUES (
    '00000000-0000-0000-0000-000000000013',
    'FEE-COLLECTION-USD',
    'REVENUE',
    'KoreNet Fee Collection Account (USD)',
    'ACTIVE',
    'FEE',
    'USD',
    'SYSTEM',
    'KORENET_FEES',
    'KoreNet Fees',
    'VERIFIED',
    'CLEARED',
    'SYSTEM'
);

-- Reserve Account
INSERT INTO ledger.LedgerAccounts (
    Id,
    AccountId,
    AccountType,
    AccountName,
    AccountStatus,
    AccountClass,
    CurrencyCode,
    OwnerType,
    OwnerId,
    OwnerName,
    KycStatus,
    AmlStatus,
    CreatedBy
)
VALUES (
    '00000000-0000-0000-0000-000000000014',
    'RESERVE-MASTER-USD',
    'ASSET',
    'KoreNet Reserve Account (USD)',
    'ACTIVE',
    'RESERVE',
    'USD',
    'SYSTEM',
    'KORENET_RESERVE',
    'KoreNet Reserve',
    'VERIFIED',
    'CLEARED',
    'SYSTEM'
);

-- ============================================================================
-- SEED: Initial Account Balances
-- ============================================================================

INSERT INTO ledger.AccountBalances (
    Id,
    AccountId,
    AvailableBalance,
    PendingBalance,
    HoldBalance,
    LedgerBalance,
    CurrencyCode,
    BalanceDate,
    BalanceHash,
    SnapshotType,
    CreatedBy
)
VALUES 
(
    '00000000-0000-0000-0000-000000000020',
    'TREASURY-MASTER-USD',
    0,
    0,
    0,
    0,
    'USD',
    CAST(SYSUTCDATETIME() AS DATE),
    'TREASURY_BALANCE_HASH_GENESIS',
    'REALTIME',
    'SYSTEM'
),
(
    '00000000-0000-0000-0000-000000000021',
    'SETTLEMENT-MASTER-USD',
    0,
    0,
    0,
    0,
    'USD',
    CAST(SYSUTCDATETIME() AS DATE),
    'SETTLEMENT_BALANCE_HASH_GENESIS',
    'REALTIME',
    'SYSTEM'
),
(
    '00000000-0000-0000-0000-000000000022',
    'SUSPENSE-MASTER-USD',
    0,
    0,
    0,
    0,
    'USD',
    CAST(SYSUTCDATETIME() AS DATE),
    'SUSPENSE_BALANCE_HASH_GENESIS',
    'REALTIME',
    'SYSTEM'
),
(
    '00000000-0000-0000-0000-000000000023',
    'FEE-COLLECTION-USD',
    0,
    0,
    0,
    0,
    'USD',
    CAST(SYSUTCDATETIME() AS DATE),
    'FEE_BALANCE_HASH_GENESIS',
    'REALTIME',
    'SYSTEM'
),
(
    '00000000-0000-0000-0000-000000000024',
    'RESERVE-MASTER-USD',
    0,
    0,
    0,
    0,
    'USD',
    CAST(SYSUTCDATETIME() AS DATE),
    'RESERVE_BALANCE_HASH_GENESIS',
    'REALTIME',
    'SYSTEM'
);

-- ============================================================================
-- SEED: Initial Liquidity State
-- ============================================================================

INSERT INTO ledger.LiquidityStates (
    Id,
    StateId,
    PoolId,
    PoolName,
    PoolType,
    CurrencyCode,
    TotalLiquidity,
    AvailableLiquidity,
    ReservedLiquidity,
    PendingInflow,
    PendingOutflow,
    LiquidityStatus,
    StateDate,
    StateHash,
    CreatedBy
)
VALUES (
    '00000000-0000-0000-0000-000000000030',
    'LIQUIDITY-STATE-GENESIS',
    'TREASURY-POOL-USD',
    'KoreNet Treasury Liquidity Pool (USD)',
    'TREASURY',
    'USD',
    0,
    0,
    0,
    0,
    0,
    'NORMAL',
    CAST(SYSUTCDATETIME() AS DATE),
    'LIQUIDITY_STATE_HASH_GENESIS',
    'SYSTEM'
);

-- ============================================================================
-- SEED: System Genesis Forensic Event
-- ============================================================================

INSERT INTO ledger.ForensicEvents (
    Id,
    EventId,
    EventType,
    EventCategory,
    EventSeverity,
    SourceSystem,
    SourceComponent,
    ActorType,
    ActorId,
    ActorName,
    EventDescription,
    EventDataJson,
    EventHash,
    GenesisAnchorId,
    CreatedBy
)
VALUES (
    '00000000-0000-0000-0000-000000000040',
    'FORENSIC-EVENT-GENESIS',
    'SYSTEM_GENESIS',
    'SYSTEM',
    'INFO',
    'KORENET',
    'LEDGER_INITIALIZATION',
    'SYSTEM',
    'KORENET_SYSTEM',
    'KoreNet System',
    'KoreNet Authoritative Ledger System Genesis - Initial system setup completed',
    '{"event": "SYSTEM_GENESIS", "version": "7.7.7", "timestamp": "' + CONVERT(NVARCHAR(30), SYSUTCDATETIME(), 126) + '"}',
    'FORENSIC_EVENT_HASH_GENESIS',
    '00000000-0000-0000-0000-000000000001',
    'SYSTEM'
);

PRINT 'Seed data insertion completed successfully.';
GO
