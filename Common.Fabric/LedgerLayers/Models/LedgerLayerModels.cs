using System;
using System.Collections.Generic;

namespace Common.Fabric.LedgerLayers.Models
{
    public enum LedgerLayerType
    {
        SLT,
        DLT,
        BEL
    }

    public enum LedgerEntryType
    {
        Debit,
        Credit
    }

    public enum LedgerLayerState
    {
        INITIATED,
        VISIBLE,
        DEPENDABLE,
        AVAILABLE,
        SPENDABLE,
        SETTLED,
        FINAL
    }

    public enum ConsensusState
    {
        PENDING,
        VALIDATING,
        CONFIRMED,
        REJECTED,
        FINALIZED
    }

    public class LedgerEntry
    {
        public string EntryId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public LedgerEntryType EntryType { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public LedgerLayerState State { get; set; } = LedgerLayerState.INITIATED;
        public string Description { get; set; } = string.Empty;
        public string CounterpartyAccountId { get; set; } = string.Empty;
        public LedgerLayerType SourceLayer { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }

    public class LedgerPostingRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string DebitAccountId { get; set; } = string.Empty;
        public string CreditAccountId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public LedgerLayerType? PreferredLayer { get; set; }
        public bool RequireAllLayers { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class LayerPostingResult
    {
        public string PostingId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public LedgerLayerType Layer { get; set; }
        public LedgerEntry DebitEntry { get; set; } = new();
        public LedgerEntry CreditEntry { get; set; } = new();
        public LedgerLayerState CurrentState { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string BlockHash { get; set; } = string.Empty;
        public DateTime PostedAt { get; set; }
        public TimeSpan ProcessingTime { get; set; }
        public List<string> Errors { get; set; } = new();
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class LedgerVerificationResult
    {
        public string VerificationId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public bool IsVerified { get; set; }
        public LedgerLayerType Layer { get; set; }
        public string CryptographicProof { get; set; } = string.Empty;
        public string MerkleRoot { get; set; } = string.Empty;
        public int ConfirmationCount { get; set; }
        public DateTime VerifiedAt { get; set; }
        public List<string> ValidationErrors { get; set; } = new();
    }

    public class LayerReconciliationResult
    {
        public string ReconciliationId { get; set; } = string.Empty;
        public bool IsReconciled { get; set; }
        public int TotalEntries { get; set; }
        public int MatchedEntries { get; set; }
        public int MismatchedEntries { get; set; }
        public decimal TotalDebitAmount { get; set; }
        public decimal TotalCreditAmount { get; set; }
        public decimal BalanceDifference { get; set; }
        public List<LedgerLayerType> LayersReconciled { get; set; } = new();
        public List<ReconciliationBreak> Breaks { get; set; } = new();
        public DateTime ReconciledAt { get; set; }
    }

    public class ReconciliationBreak
    {
        public string EntryId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public LedgerLayerType SourceLayer { get; set; }
        public LedgerLayerType TargetLayer { get; set; }
        public string BreakType { get; set; } = string.Empty;
        public decimal ExpectedAmount { get; set; }
        public decimal ActualAmount { get; set; }
        public string Description { get; set; } = string.Empty;
    }

    public class LedgerQueryRequest
    {
        public string? TransactionId { get; set; }
        public string? AccountId { get; set; }
        public string? VaultId { get; set; }
        public string? KoreId { get; set; }
        public LedgerLayerType? Layer { get; set; }
        public LedgerLayerState? State { get; set; }
        public DateTime? FromDate { get; set; }
        public DateTime? ToDate { get; set; }
        public int PageSize { get; set; } = 100;
        public int PageNumber { get; set; } = 1;
    }

    public class LedgerQueryResult
    {
        public string QueryId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<LedgerEntry> Entries { get; set; } = new();
        public int TotalCount { get; set; }
        public int PageSize { get; set; }
        public int PageNumber { get; set; }
        public DateTime QueriedAt { get; set; }
    }

    public class LedgerLayerHealthStatus
    {
        public LedgerLayerType Layer { get; set; }
        public string Status { get; set; } = string.Empty;
        public bool IsOperational { get; set; }
        public int ActiveNodes { get; set; }
        public int TotalEntries { get; set; }
        public long LatestBlockNumber { get; set; }
        public string LatestBlockHash { get; set; } = string.Empty;
        public double AveragePostingTimeMs { get; set; }
        public DateTime LastActivityAt { get; set; }
        public DateTime CheckedAt { get; set; }
        public Dictionary<string, object> Metrics { get; set; } = new();
    }

    public class CrossLayerSyncResult
    {
        public string SyncId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public LedgerLayerType SourceLayer { get; set; }
        public LedgerLayerType TargetLayer { get; set; }
        public int EntriesSynced { get; set; }
        public int EntriesFailed { get; set; }
        public string SyncHash { get; set; } = string.Empty;
        public DateTime SyncedAt { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class OrchestratedPostingResult
    {
        public string OrchestrationId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public Dictionary<LedgerLayerType, LayerPostingResult> LayerResults { get; set; } = new();
        public LedgerLayerState FinalState { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string ConsolidatedHash { get; set; } = string.Empty;
        public bool IsFullyReconciled { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan TotalProcessingTime { get; set; }
        public List<string> BroadcastTargets { get; set; } = new();
        public List<string> Errors { get; set; } = new();
    }
}
