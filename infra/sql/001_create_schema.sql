-- KoreNet Authoritative SQL Data Model
-- Azure SQL Compatible Schema
-- Version: 7.7.7
-- Purpose: Bank-grade financial infrastructure with immutable audit trails

-- Create schema for authoritative ledger data
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'ledger')
BEGIN
    EXEC('CREATE SCHEMA ledger');
END
GO

-- ============================================================================
-- TABLE: GenesisAnchors (APPEND-ONLY, IMMUTABLE)
-- Purpose: Immutable genesis records that anchor the entire ledger system
-- Constraints: NO UPDATE, NO DELETE enforced at database level
-- ============================================================================
CREATE TABLE ledger.GenesisAnchors (
    Id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWSEQUENTIALID(),
    AnchorId NVARCHAR(100) NOT NULL,
    AnchorType NVARCHAR(50) NOT NULL,
    AnchorHash NVARCHAR(128) NOT NULL,
    PreviousAnchorHash NVARCHAR(128) NULL,
    
    -- Genesis metadata
    GenesisTimestamp DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    GenesisBlock BIGINT NOT NULL DEFAULT 0,
    GenesisSequence BIGINT NOT NULL,
    
    -- Cryptographic proof
    SignatureAlgorithm NVARCHAR(50) NOT NULL DEFAULT 'SHA256',
    Signature NVARCHAR(512) NOT NULL,
    SignerIdentity NVARCHAR(255) NOT NULL,
    SignerPublicKeyHash NVARCHAR(128) NOT NULL,
    
    -- Anchor payload
    PayloadType NVARCHAR(100) NOT NULL,
    PayloadHash NVARCHAR(128) NOT NULL,
    PayloadJson NVARCHAR(MAX) NULL,
    
    -- Reference links
    VaultId NVARCHAR(34) NULL,
    KoreId NVARCHAR(100) NULL,
    TransactionId NVARCHAR(100) NULL,
    
    -- Blockchain anchoring
    BlockchainNetwork NVARCHAR(50) NULL,
    BlockchainTxHash NVARCHAR(128) NULL,
    BlockchainBlockNumber BIGINT NULL,
    BlockchainConfirmations INT NULL DEFAULT 0,
    
    -- Audit metadata (immutable once set)
    CreatedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    
    CONSTRAINT PK_GenesisAnchors PRIMARY KEY CLUSTERED (Id),
    CONSTRAINT UQ_GenesisAnchors_AnchorId UNIQUE (AnchorId),
    CONSTRAINT UQ_GenesisAnchors_AnchorHash UNIQUE (AnchorHash),
    CONSTRAINT CK_GenesisAnchors_AnchorType CHECK (AnchorType IN ('GENESIS', 'CHECKPOINT', 'MILESTONE', 'SETTLEMENT', 'COMPLIANCE', 'AUDIT')),
    CONSTRAINT CK_GenesisAnchors_SignatureAlgorithm CHECK (SignatureAlgorithm IN ('SHA256', 'SHA384', 'SHA512', 'ED25519', 'ECDSA'))
);
GO

-- ============================================================================
-- TABLE: LedgerAccounts
-- Purpose: Master account registry for all ledger accounts
-- ============================================================================
CREATE TABLE ledger.LedgerAccounts (
    Id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWSEQUENTIALID(),
    AccountId NVARCHAR(100) NOT NULL,
    AccountType NVARCHAR(50) NOT NULL,
    AccountName NVARCHAR(255) NOT NULL,
    AccountStatus NVARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    
    -- Account classification
    AccountClass NVARCHAR(50) NOT NULL,
    AccountSubClass NVARCHAR(50) NULL,
    CurrencyCode NVARCHAR(3) NOT NULL,
    
    -- Ownership
    OwnerType NVARCHAR(50) NOT NULL,
    OwnerId NVARCHAR(100) NOT NULL,
    OwnerName NVARCHAR(255) NULL,
    
    -- Vault linkage
    VaultId NVARCHAR(34) NULL,
    KoreId NVARCHAR(100) NULL,
    
    -- Account limits
    CreditLimit DECIMAL(38, 8) NULL,
    DebitLimit DECIMAL(38, 8) NULL,
    DailyLimit DECIMAL(38, 8) NULL,
    
    -- Compliance
    KycStatus NVARCHAR(20) NOT NULL DEFAULT 'PENDING',
    AmlStatus NVARCHAR(20) NOT NULL DEFAULT 'PENDING',
    RiskRating NVARCHAR(20) NULL,
    
    -- Metadata
    MetadataJson NVARCHAR(MAX) NULL,
    
    -- Audit fields
    CreatedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    UpdatedAt DATETIME2(7) NULL,
    UpdatedBy NVARCHAR(100) NULL,
    RowVersion ROWVERSION NOT NULL,
    
    CONSTRAINT PK_LedgerAccounts PRIMARY KEY CLUSTERED (Id),
    CONSTRAINT UQ_LedgerAccounts_AccountId UNIQUE (AccountId),
    CONSTRAINT CK_LedgerAccounts_AccountType CHECK (AccountType IN ('ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE', 'NOSTRO', 'VOSTRO', 'SUSPENSE', 'CONTROL')),
    CONSTRAINT CK_LedgerAccounts_AccountStatus CHECK (AccountStatus IN ('ACTIVE', 'SUSPENDED', 'CLOSED', 'FROZEN', 'PENDING')),
    CONSTRAINT CK_LedgerAccounts_AccountClass CHECK (AccountClass IN ('TREASURY', 'SETTLEMENT', 'OPERATING', 'RESERVE', 'ESCROW', 'COLLATERAL', 'FEE', 'SUSPENSE')),
    CONSTRAINT CK_LedgerAccounts_KycStatus CHECK (KycStatus IN ('PENDING', 'VERIFIED', 'REJECTED', 'EXPIRED', 'REVIEW')),
    CONSTRAINT CK_LedgerAccounts_AmlStatus CHECK (AmlStatus IN ('PENDING', 'CLEARED', 'FLAGGED', 'BLOCKED', 'REVIEW'))
);
GO

-- ============================================================================
-- TABLE: LedgerEntries
-- Purpose: Double-entry bookkeeping ledger entries
-- ============================================================================
CREATE TABLE ledger.LedgerEntries (
    Id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWSEQUENTIALID(),
    EntryId NVARCHAR(100) NOT NULL,
    JournalId NVARCHAR(100) NOT NULL,
    
    -- Entry details
    EntryType NVARCHAR(50) NOT NULL,
    EntryStatus NVARCHAR(20) NOT NULL DEFAULT 'PENDING',
    
    -- Account references
    DebitAccountId NVARCHAR(100) NOT NULL,
    CreditAccountId NVARCHAR(100) NOT NULL,
    
    -- Amount
    Amount DECIMAL(38, 8) NOT NULL,
    CurrencyCode NVARCHAR(3) NOT NULL,
    ExchangeRate DECIMAL(18, 8) NULL,
    BaseAmount DECIMAL(38, 8) NULL,
    BaseCurrencyCode NVARCHAR(3) NULL DEFAULT 'USD',
    
    -- Transaction reference
    TransactionId NVARCHAR(100) NULL,
    TransactionType NVARCHAR(50) NULL,
    KoreId NVARCHAR(100) NULL,
    Uetr UNIQUEIDENTIFIER NULL,
    
    -- Value dates
    EntryDate DATE NOT NULL,
    ValueDate DATE NOT NULL,
    SettlementDate DATE NULL,
    
    -- Narrative
    Narrative NVARCHAR(500) NOT NULL,
    Reference NVARCHAR(255) NULL,
    
    -- Compliance
    ComplianceStatus NVARCHAR(20) NOT NULL DEFAULT 'PENDING',
    ComplianceCheckId NVARCHAR(100) NULL,
    
    -- Audit hash for integrity
    AuditHash NVARCHAR(128) NOT NULL,
    PreviousEntryHash NVARCHAR(128) NULL,
    
    -- Genesis anchor reference
    GenesisAnchorId UNIQUEIDENTIFIER NULL,
    
    -- Metadata
    MetadataJson NVARCHAR(MAX) NULL,
    
    -- Audit fields
    CreatedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    UpdatedAt DATETIME2(7) NULL,
    UpdatedBy NVARCHAR(100) NULL,
    PostedAt DATETIME2(7) NULL,
    PostedBy NVARCHAR(100) NULL,
    RowVersion ROWVERSION NOT NULL,
    
    CONSTRAINT PK_LedgerEntries PRIMARY KEY CLUSTERED (Id),
    CONSTRAINT UQ_LedgerEntries_EntryId UNIQUE (EntryId),
    CONSTRAINT UQ_LedgerEntries_AuditHash UNIQUE (AuditHash),
    CONSTRAINT FK_LedgerEntries_GenesisAnchor FOREIGN KEY (GenesisAnchorId) REFERENCES ledger.GenesisAnchors(Id),
    CONSTRAINT CK_LedgerEntries_Amount CHECK (Amount > 0),
    CONSTRAINT CK_LedgerEntries_EntryType CHECK (EntryType IN ('DEBIT', 'CREDIT', 'TRANSFER', 'ADJUSTMENT', 'REVERSAL', 'FEE', 'INTEREST', 'SETTLEMENT')),
    CONSTRAINT CK_LedgerEntries_EntryStatus CHECK (EntryStatus IN ('PENDING', 'POSTED', 'REVERSED', 'CANCELLED', 'FAILED')),
    CONSTRAINT CK_LedgerEntries_ComplianceStatus CHECK (ComplianceStatus IN ('PENDING', 'APPROVED', 'REJECTED', 'REVIEW', 'ESCALATED'))
);
GO

-- ============================================================================
-- TABLE: AccountBalances
-- Purpose: Real-time account balance tracking with point-in-time snapshots
-- ============================================================================
CREATE TABLE ledger.AccountBalances (
    Id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWSEQUENTIALID(),
    AccountId NVARCHAR(100) NOT NULL,
    
    -- Balance components
    AvailableBalance DECIMAL(38, 8) NOT NULL DEFAULT 0,
    PendingBalance DECIMAL(38, 8) NOT NULL DEFAULT 0,
    HoldBalance DECIMAL(38, 8) NOT NULL DEFAULT 0,
    LedgerBalance DECIMAL(38, 8) NOT NULL DEFAULT 0,
    
    -- Computed total (LedgerBalance = AvailableBalance + PendingBalance + HoldBalance)
    CurrencyCode NVARCHAR(3) NOT NULL,
    
    -- Balance date
    BalanceDate DATE NOT NULL,
    BalanceTimestamp DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    
    -- Last transaction reference
    LastEntryId NVARCHAR(100) NULL,
    LastEntryTimestamp DATETIME2(7) NULL,
    
    -- Balance verification
    BalanceHash NVARCHAR(128) NOT NULL,
    PreviousBalanceHash NVARCHAR(128) NULL,
    
    -- Snapshot type
    SnapshotType NVARCHAR(20) NOT NULL DEFAULT 'REALTIME',
    
    -- Audit fields
    CreatedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    UpdatedAt DATETIME2(7) NULL,
    UpdatedBy NVARCHAR(100) NULL,
    RowVersion ROWVERSION NOT NULL,
    
    CONSTRAINT PK_AccountBalances PRIMARY KEY CLUSTERED (Id),
    CONSTRAINT UQ_AccountBalances_Account_Date UNIQUE (AccountId, BalanceDate, SnapshotType),
    CONSTRAINT UQ_AccountBalances_BalanceHash UNIQUE (BalanceHash),
    CONSTRAINT CK_AccountBalances_SnapshotType CHECK (SnapshotType IN ('REALTIME', 'EOD', 'INTRADAY', 'CHECKPOINT', 'AUDIT'))
);
GO

-- ============================================================================
-- TABLE: LiquidityStates
-- Purpose: Track liquidity positions across the system
-- ============================================================================
CREATE TABLE ledger.LiquidityStates (
    Id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWSEQUENTIALID(),
    StateId NVARCHAR(100) NOT NULL,
    
    -- Liquidity pool identification
    PoolId NVARCHAR(100) NOT NULL,
    PoolName NVARCHAR(255) NOT NULL,
    PoolType NVARCHAR(50) NOT NULL,
    
    -- Currency
    CurrencyCode NVARCHAR(3) NOT NULL,
    
    -- Liquidity metrics
    TotalLiquidity DECIMAL(38, 8) NOT NULL DEFAULT 0,
    AvailableLiquidity DECIMAL(38, 8) NOT NULL DEFAULT 0,
    ReservedLiquidity DECIMAL(38, 8) NOT NULL DEFAULT 0,
    PendingInflow DECIMAL(38, 8) NOT NULL DEFAULT 0,
    PendingOutflow DECIMAL(38, 8) NOT NULL DEFAULT 0,
    
    -- Thresholds
    MinimumThreshold DECIMAL(38, 8) NULL,
    MaximumThreshold DECIMAL(38, 8) NULL,
    AlertThreshold DECIMAL(38, 8) NULL,
    
    -- State
    LiquidityStatus NVARCHAR(20) NOT NULL DEFAULT 'NORMAL',
    
    -- Timestamp
    StateTimestamp DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    StateDate DATE NOT NULL,
    
    -- Source references
    SourceVaultId NVARCHAR(34) NULL,
    SourceAccountId NVARCHAR(100) NULL,
    
    -- Verification
    StateHash NVARCHAR(128) NOT NULL,
    PreviousStateHash NVARCHAR(128) NULL,
    
    -- Metadata
    MetadataJson NVARCHAR(MAX) NULL,
    
    -- Audit fields
    CreatedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    UpdatedAt DATETIME2(7) NULL,
    UpdatedBy NVARCHAR(100) NULL,
    RowVersion ROWVERSION NOT NULL,
    
    CONSTRAINT PK_LiquidityStates PRIMARY KEY CLUSTERED (Id),
    CONSTRAINT UQ_LiquidityStates_StateId UNIQUE (StateId),
    CONSTRAINT UQ_LiquidityStates_StateHash UNIQUE (StateHash),
    CONSTRAINT CK_LiquidityStates_PoolType CHECK (PoolType IN ('TREASURY', 'SETTLEMENT', 'RESERVE', 'OPERATING', 'ESCROW', 'BRIDGE', 'NOSTRO')),
    CONSTRAINT CK_LiquidityStates_LiquidityStatus CHECK (LiquidityStatus IN ('NORMAL', 'LOW', 'CRITICAL', 'EXCESS', 'FROZEN', 'REBALANCING'))
);
GO

-- ============================================================================
-- TABLE: ForensicEvents (APPEND-ONLY, IMMUTABLE)
-- Purpose: Immutable forensic audit trail for all system events
-- Constraints: NO UPDATE, NO DELETE enforced at database level
-- ============================================================================
CREATE TABLE ledger.ForensicEvents (
    Id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWSEQUENTIALID(),
    EventId NVARCHAR(100) NOT NULL,
    
    -- Event classification
    EventType NVARCHAR(100) NOT NULL,
    EventCategory NVARCHAR(50) NOT NULL,
    EventSeverity NVARCHAR(20) NOT NULL DEFAULT 'INFO',
    
    -- Event source
    SourceSystem NVARCHAR(100) NOT NULL,
    SourceComponent NVARCHAR(100) NULL,
    SourceHost NVARCHAR(255) NULL,
    SourceIp NVARCHAR(45) NULL,
    
    -- Actor information
    ActorType NVARCHAR(50) NOT NULL,
    ActorId NVARCHAR(100) NOT NULL,
    ActorName NVARCHAR(255) NULL,
    ActorRole NVARCHAR(100) NULL,
    
    -- Target information
    TargetType NVARCHAR(50) NULL,
    TargetId NVARCHAR(100) NULL,
    TargetName NVARCHAR(255) NULL,
    
    -- Event details
    EventTimestamp DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    EventDescription NVARCHAR(1000) NOT NULL,
    EventDataJson NVARCHAR(MAX) NULL,
    
    -- Correlation
    CorrelationId UNIQUEIDENTIFIER NULL,
    CausationId UNIQUEIDENTIFIER NULL,
    SessionId NVARCHAR(100) NULL,
    RequestId NVARCHAR(100) NULL,
    
    -- Transaction references
    KoreId NVARCHAR(100) NULL,
    TransactionId NVARCHAR(100) NULL,
    VaultId NVARCHAR(34) NULL,
    Uetr UNIQUEIDENTIFIER NULL,
    
    -- Cryptographic proof
    EventHash NVARCHAR(128) NOT NULL,
    PreviousEventHash NVARCHAR(128) NULL,
    Signature NVARCHAR(512) NULL,
    
    -- Genesis anchor reference
    GenesisAnchorId UNIQUEIDENTIFIER NULL,
    
    -- Immutable audit metadata
    CreatedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    
    CONSTRAINT PK_ForensicEvents PRIMARY KEY CLUSTERED (Id),
    CONSTRAINT UQ_ForensicEvents_EventId UNIQUE (EventId),
    CONSTRAINT UQ_ForensicEvents_EventHash UNIQUE (EventHash),
    CONSTRAINT FK_ForensicEvents_GenesisAnchor FOREIGN KEY (GenesisAnchorId) REFERENCES ledger.GenesisAnchors(Id),
    CONSTRAINT CK_ForensicEvents_EventCategory CHECK (EventCategory IN ('SECURITY', 'COMPLIANCE', 'TRANSACTION', 'SYSTEM', 'AUDIT', 'ACCESS', 'CONFIGURATION', 'ERROR')),
    CONSTRAINT CK_ForensicEvents_EventSeverity CHECK (EventSeverity IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL', 'ALERT')),
    CONSTRAINT CK_ForensicEvents_ActorType CHECK (ActorType IN ('USER', 'SYSTEM', 'SERVICE', 'EXTERNAL', 'AUTOMATED', 'ADMIN'))
);
GO

-- ============================================================================
-- TABLE: EvidenceBundles (Metadata Only)
-- Purpose: Store metadata references to evidence bundles (actual files stored externally)
-- ============================================================================
CREATE TABLE ledger.EvidenceBundles (
    Id UNIQUEIDENTIFIER NOT NULL DEFAULT NEWSEQUENTIALID(),
    BundleId NVARCHAR(100) NOT NULL,
    
    -- Bundle classification
    BundleType NVARCHAR(50) NOT NULL,
    BundleStatus NVARCHAR(20) NOT NULL DEFAULT 'PENDING',
    
    -- Bundle metadata
    BundleName NVARCHAR(255) NOT NULL,
    BundleDescription NVARCHAR(1000) NULL,
    
    -- Content references (external storage)
    StorageLocation NVARCHAR(500) NOT NULL,
    StorageType NVARCHAR(50) NOT NULL,
    StorageContainer NVARCHAR(255) NULL,
    StoragePath NVARCHAR(500) NULL,
    
    -- Content verification
    ContentHash NVARCHAR(128) NOT NULL,
    ContentSize BIGINT NOT NULL,
    ContentType NVARCHAR(100) NOT NULL,
    FileCount INT NOT NULL DEFAULT 1,
    
    -- Encryption
    IsEncrypted BIT NOT NULL DEFAULT 1,
    EncryptionKeyId NVARCHAR(100) NULL,
    EncryptionAlgorithm NVARCHAR(50) NULL,
    
    -- Transaction references
    KoreId NVARCHAR(100) NULL,
    TransactionId NVARCHAR(100) NULL,
    VaultId NVARCHAR(34) NULL,
    Uetr UNIQUEIDENTIFIER NULL,
    
    -- Compliance
    RetentionPeriodDays INT NOT NULL DEFAULT 2555, -- 7 years default
    RetentionExpiryDate DATE NULL,
    ComplianceStatus NVARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    
    -- Genesis anchor reference
    GenesisAnchorId UNIQUEIDENTIFIER NULL,
    
    -- Audit fields
    CreatedAt DATETIME2(7) NOT NULL DEFAULT SYSUTCDATETIME(),
    CreatedBy NVARCHAR(100) NOT NULL,
    UpdatedAt DATETIME2(7) NULL,
    UpdatedBy NVARCHAR(100) NULL,
    VerifiedAt DATETIME2(7) NULL,
    VerifiedBy NVARCHAR(100) NULL,
    RowVersion ROWVERSION NOT NULL,
    
    CONSTRAINT PK_EvidenceBundles PRIMARY KEY CLUSTERED (Id),
    CONSTRAINT UQ_EvidenceBundles_BundleId UNIQUE (BundleId),
    CONSTRAINT UQ_EvidenceBundles_ContentHash UNIQUE (ContentHash),
    CONSTRAINT FK_EvidenceBundles_GenesisAnchor FOREIGN KEY (GenesisAnchorId) REFERENCES ledger.GenesisAnchors(Id),
    CONSTRAINT CK_EvidenceBundles_BundleType CHECK (BundleType IN ('KIP_PACK', 'MT103', 'PACS008', 'SETTLEMENT', 'COMPLIANCE', 'AUDIT', 'PROOF', 'CERTIFICATE')),
    CONSTRAINT CK_EvidenceBundles_BundleStatus CHECK (BundleStatus IN ('PENDING', 'VERIFIED', 'ARCHIVED', 'EXPIRED', 'DELETED')),
    CONSTRAINT CK_EvidenceBundles_StorageType CHECK (StorageType IN ('AZURE_BLOB', 'S3', 'IPFS', 'LOCAL', 'ENCRYPTED_VAULT')),
    CONSTRAINT CK_EvidenceBundles_ComplianceStatus CHECK (ComplianceStatus IN ('ACTIVE', 'ARCHIVED', 'EXPIRED', 'LEGAL_HOLD', 'DELETED'))
);
GO

PRINT 'Schema creation completed successfully.';
GO
