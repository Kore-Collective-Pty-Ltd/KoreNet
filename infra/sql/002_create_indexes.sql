-- KoreNet Authoritative SQL Data Model - Indexes
-- Azure SQL Compatible
-- Version: 7.7.7
-- Purpose: Indexes optimized for audit queries and financial operations

-- ============================================================================
-- INDEXES: GenesisAnchors
-- ============================================================================

-- Primary audit query indexes
CREATE NONCLUSTERED INDEX IX_GenesisAnchors_GenesisTimestamp 
    ON ledger.GenesisAnchors(GenesisTimestamp DESC)
    INCLUDE (AnchorId, AnchorType, AnchorHash);

CREATE NONCLUSTERED INDEX IX_GenesisAnchors_AnchorType 
    ON ledger.GenesisAnchors(AnchorType, GenesisTimestamp DESC);

CREATE NONCLUSTERED INDEX IX_GenesisAnchors_VaultId 
    ON ledger.GenesisAnchors(VaultId)
    WHERE VaultId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_GenesisAnchors_KoreId 
    ON ledger.GenesisAnchors(KoreId)
    WHERE KoreId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_GenesisAnchors_TransactionId 
    ON ledger.GenesisAnchors(TransactionId)
    WHERE TransactionId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_GenesisAnchors_BlockchainTxHash 
    ON ledger.GenesisAnchors(BlockchainTxHash)
    WHERE BlockchainTxHash IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_GenesisAnchors_GenesisSequence 
    ON ledger.GenesisAnchors(GenesisSequence);

CREATE NONCLUSTERED INDEX IX_GenesisAnchors_CreatedAt 
    ON ledger.GenesisAnchors(CreatedAt DESC);

-- Chain verification index
CREATE NONCLUSTERED INDEX IX_GenesisAnchors_PreviousAnchorHash 
    ON ledger.GenesisAnchors(PreviousAnchorHash)
    WHERE PreviousAnchorHash IS NOT NULL;

-- ============================================================================
-- INDEXES: LedgerAccounts
-- ============================================================================

CREATE NONCLUSTERED INDEX IX_LedgerAccounts_AccountType 
    ON ledger.LedgerAccounts(AccountType, AccountStatus);

CREATE NONCLUSTERED INDEX IX_LedgerAccounts_AccountClass 
    ON ledger.LedgerAccounts(AccountClass, CurrencyCode);

CREATE NONCLUSTERED INDEX IX_LedgerAccounts_OwnerId 
    ON ledger.LedgerAccounts(OwnerId, OwnerType);

CREATE NONCLUSTERED INDEX IX_LedgerAccounts_VaultId 
    ON ledger.LedgerAccounts(VaultId)
    WHERE VaultId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LedgerAccounts_KoreId 
    ON ledger.LedgerAccounts(KoreId)
    WHERE KoreId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LedgerAccounts_CurrencyCode 
    ON ledger.LedgerAccounts(CurrencyCode, AccountStatus);

CREATE NONCLUSTERED INDEX IX_LedgerAccounts_KycAmlStatus 
    ON ledger.LedgerAccounts(KycStatus, AmlStatus);

CREATE NONCLUSTERED INDEX IX_LedgerAccounts_CreatedAt 
    ON ledger.LedgerAccounts(CreatedAt DESC);

-- ============================================================================
-- INDEXES: LedgerEntries
-- ============================================================================

-- Primary audit query indexes
CREATE NONCLUSTERED INDEX IX_LedgerEntries_JournalId 
    ON ledger.LedgerEntries(JournalId);

CREATE NONCLUSTERED INDEX IX_LedgerEntries_EntryType_Status 
    ON ledger.LedgerEntries(EntryType, EntryStatus);

CREATE NONCLUSTERED INDEX IX_LedgerEntries_DebitAccountId 
    ON ledger.LedgerEntries(DebitAccountId, EntryDate DESC);

CREATE NONCLUSTERED INDEX IX_LedgerEntries_CreditAccountId 
    ON ledger.LedgerEntries(CreditAccountId, EntryDate DESC);

CREATE NONCLUSTERED INDEX IX_LedgerEntries_TransactionId 
    ON ledger.LedgerEntries(TransactionId)
    WHERE TransactionId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LedgerEntries_KoreId 
    ON ledger.LedgerEntries(KoreId)
    WHERE KoreId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LedgerEntries_Uetr 
    ON ledger.LedgerEntries(Uetr)
    WHERE Uetr IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LedgerEntries_EntryDate 
    ON ledger.LedgerEntries(EntryDate DESC, EntryStatus);

CREATE NONCLUSTERED INDEX IX_LedgerEntries_ValueDate 
    ON ledger.LedgerEntries(ValueDate DESC);

CREATE NONCLUSTERED INDEX IX_LedgerEntries_SettlementDate 
    ON ledger.LedgerEntries(SettlementDate)
    WHERE SettlementDate IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LedgerEntries_CurrencyCode 
    ON ledger.LedgerEntries(CurrencyCode, EntryDate DESC);

CREATE NONCLUSTERED INDEX IX_LedgerEntries_ComplianceStatus 
    ON ledger.LedgerEntries(ComplianceStatus)
    WHERE ComplianceStatus != 'APPROVED';

CREATE NONCLUSTERED INDEX IX_LedgerEntries_GenesisAnchorId 
    ON ledger.LedgerEntries(GenesisAnchorId)
    WHERE GenesisAnchorId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LedgerEntries_CreatedAt 
    ON ledger.LedgerEntries(CreatedAt DESC);

CREATE NONCLUSTERED INDEX IX_LedgerEntries_PostedAt 
    ON ledger.LedgerEntries(PostedAt DESC)
    WHERE PostedAt IS NOT NULL;

-- Chain verification index
CREATE NONCLUSTERED INDEX IX_LedgerEntries_PreviousEntryHash 
    ON ledger.LedgerEntries(PreviousEntryHash)
    WHERE PreviousEntryHash IS NOT NULL;

-- ============================================================================
-- INDEXES: AccountBalances
-- ============================================================================

CREATE NONCLUSTERED INDEX IX_AccountBalances_AccountId 
    ON ledger.AccountBalances(AccountId, BalanceDate DESC);

CREATE NONCLUSTERED INDEX IX_AccountBalances_BalanceDate 
    ON ledger.AccountBalances(BalanceDate DESC, SnapshotType);

CREATE NONCLUSTERED INDEX IX_AccountBalances_CurrencyCode 
    ON ledger.AccountBalances(CurrencyCode, BalanceDate DESC);

CREATE NONCLUSTERED INDEX IX_AccountBalances_SnapshotType 
    ON ledger.AccountBalances(SnapshotType, BalanceTimestamp DESC);

CREATE NONCLUSTERED INDEX IX_AccountBalances_LastEntryId 
    ON ledger.AccountBalances(LastEntryId)
    WHERE LastEntryId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_AccountBalances_CreatedAt 
    ON ledger.AccountBalances(CreatedAt DESC);

-- Chain verification index
CREATE NONCLUSTERED INDEX IX_AccountBalances_PreviousBalanceHash 
    ON ledger.AccountBalances(PreviousBalanceHash)
    WHERE PreviousBalanceHash IS NOT NULL;

-- ============================================================================
-- INDEXES: LiquidityStates
-- ============================================================================

CREATE NONCLUSTERED INDEX IX_LiquidityStates_PoolId 
    ON ledger.LiquidityStates(PoolId, StateTimestamp DESC);

CREATE NONCLUSTERED INDEX IX_LiquidityStates_PoolType 
    ON ledger.LiquidityStates(PoolType, LiquidityStatus);

CREATE NONCLUSTERED INDEX IX_LiquidityStates_CurrencyCode 
    ON ledger.LiquidityStates(CurrencyCode, StateDate DESC);

CREATE NONCLUSTERED INDEX IX_LiquidityStates_LiquidityStatus 
    ON ledger.LiquidityStates(LiquidityStatus)
    WHERE LiquidityStatus != 'NORMAL';

CREATE NONCLUSTERED INDEX IX_LiquidityStates_StateDate 
    ON ledger.LiquidityStates(StateDate DESC, StateTimestamp DESC);

CREATE NONCLUSTERED INDEX IX_LiquidityStates_SourceVaultId 
    ON ledger.LiquidityStates(SourceVaultId)
    WHERE SourceVaultId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LiquidityStates_SourceAccountId 
    ON ledger.LiquidityStates(SourceAccountId)
    WHERE SourceAccountId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_LiquidityStates_CreatedAt 
    ON ledger.LiquidityStates(CreatedAt DESC);

-- Chain verification index
CREATE NONCLUSTERED INDEX IX_LiquidityStates_PreviousStateHash 
    ON ledger.LiquidityStates(PreviousStateHash)
    WHERE PreviousStateHash IS NOT NULL;

-- ============================================================================
-- INDEXES: ForensicEvents
-- ============================================================================

-- Primary audit query indexes
CREATE NONCLUSTERED INDEX IX_ForensicEvents_EventTimestamp 
    ON ledger.ForensicEvents(EventTimestamp DESC)
    INCLUDE (EventId, EventType, EventCategory, EventSeverity);

CREATE NONCLUSTERED INDEX IX_ForensicEvents_EventType 
    ON ledger.ForensicEvents(EventType, EventTimestamp DESC);

CREATE NONCLUSTERED INDEX IX_ForensicEvents_EventCategory 
    ON ledger.ForensicEvents(EventCategory, EventTimestamp DESC);

CREATE NONCLUSTERED INDEX IX_ForensicEvents_EventSeverity 
    ON ledger.ForensicEvents(EventSeverity, EventTimestamp DESC)
    WHERE EventSeverity IN ('ERROR', 'CRITICAL', 'ALERT');

CREATE NONCLUSTERED INDEX IX_ForensicEvents_SourceSystem 
    ON ledger.ForensicEvents(SourceSystem, EventTimestamp DESC);

CREATE NONCLUSTERED INDEX IX_ForensicEvents_ActorId 
    ON ledger.ForensicEvents(ActorId, ActorType, EventTimestamp DESC);

CREATE NONCLUSTERED INDEX IX_ForensicEvents_TargetId 
    ON ledger.ForensicEvents(TargetId, TargetType)
    WHERE TargetId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_ForensicEvents_CorrelationId 
    ON ledger.ForensicEvents(CorrelationId)
    WHERE CorrelationId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_ForensicEvents_SessionId 
    ON ledger.ForensicEvents(SessionId)
    WHERE SessionId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_ForensicEvents_KoreId 
    ON ledger.ForensicEvents(KoreId)
    WHERE KoreId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_ForensicEvents_TransactionId 
    ON ledger.ForensicEvents(TransactionId)
    WHERE TransactionId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_ForensicEvents_VaultId 
    ON ledger.ForensicEvents(VaultId)
    WHERE VaultId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_ForensicEvents_Uetr 
    ON ledger.ForensicEvents(Uetr)
    WHERE Uetr IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_ForensicEvents_GenesisAnchorId 
    ON ledger.ForensicEvents(GenesisAnchorId)
    WHERE GenesisAnchorId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_ForensicEvents_CreatedAt 
    ON ledger.ForensicEvents(CreatedAt DESC);

-- Chain verification index
CREATE NONCLUSTERED INDEX IX_ForensicEvents_PreviousEventHash 
    ON ledger.ForensicEvents(PreviousEventHash)
    WHERE PreviousEventHash IS NOT NULL;

-- ============================================================================
-- INDEXES: EvidenceBundles
-- ============================================================================

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_BundleType 
    ON ledger.EvidenceBundles(BundleType, BundleStatus);

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_BundleStatus 
    ON ledger.EvidenceBundles(BundleStatus, CreatedAt DESC);

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_StorageType 
    ON ledger.EvidenceBundles(StorageType, StorageLocation);

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_KoreId 
    ON ledger.EvidenceBundles(KoreId)
    WHERE KoreId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_TransactionId 
    ON ledger.EvidenceBundles(TransactionId)
    WHERE TransactionId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_VaultId 
    ON ledger.EvidenceBundles(VaultId)
    WHERE VaultId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_Uetr 
    ON ledger.EvidenceBundles(Uetr)
    WHERE Uetr IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_RetentionExpiryDate 
    ON ledger.EvidenceBundles(RetentionExpiryDate)
    WHERE RetentionExpiryDate IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_ComplianceStatus 
    ON ledger.EvidenceBundles(ComplianceStatus);

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_GenesisAnchorId 
    ON ledger.EvidenceBundles(GenesisAnchorId)
    WHERE GenesisAnchorId IS NOT NULL;

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_CreatedAt 
    ON ledger.EvidenceBundles(CreatedAt DESC);

CREATE NONCLUSTERED INDEX IX_EvidenceBundles_VerifiedAt 
    ON ledger.EvidenceBundles(VerifiedAt DESC)
    WHERE VerifiedAt IS NOT NULL;

PRINT 'Index creation completed successfully.';
GO
