using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Common.Fabric.Genesis.Activation
{
    /// <summary>
    /// Phase 2: Activation Models
    /// Provides state machine for genesis activation and vault posting engine.
    /// </summary>

    /// <summary>
    /// Activation state machine states.
    /// Transitions: GENESIS_LOCKED -> ACTIVATION_PENDING -> ACTIVE
    /// </summary>
    public enum ActivationState
    {
        GENESIS_LOCKED,
        ACTIVATION_PENDING,
        ACTIVE,
        SUSPENDED,
        DEACTIVATED
    }

    /// <summary>
    /// Posting admissibility status for debit/credit operations.
    /// </summary>
    public enum PostingAdmissibility
    {
        ADMISSIBLE,
        INSUFFICIENT_BALANCE,
        LIMIT_EXCEEDED,
        VAULT_LOCKED,
        COMPLIANCE_HOLD,
        EPOCH_MISMATCH,
        SIGNATURE_REQUIRED,
        REJECTED
    }

    /// <summary>
    /// Sentinel observer mode for monitoring.
    /// </summary>
    public enum SentinelObserverMode
    {
        PASSIVE,
        WATCHING,
        ALERTING,
        ESCALATING
    }

    /// <summary>
    /// Activation record tracking state transitions.
    /// </summary>
    public class ActivationRecord
    {
        public long Id { get; set; }
        public string ActivationId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public ActivationState CurrentState { get; set; } = ActivationState.GENESIS_LOCKED;
        public ActivationState? PreviousState { get; set; }
        public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? ActivatedAtUtc { get; set; }
        public DateTime? LastTransitionAtUtc { get; set; }
        public string TransitionedBy { get; set; } = string.Empty;
        public string TransitionReason { get; set; } = string.Empty;
        public string LickSignature { get; set; } = string.Empty;
        public string LickTimestamp { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Vault posting entry for debit/credit operations.
    /// </summary>
    public class VaultPostingEntry
    {
        public long Id { get; set; }
        public string PostingId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public PostingType Type { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public decimal BalanceBefore { get; set; }
        public decimal BalanceAfter { get; set; }
        public PostingAdmissibility Admissibility { get; set; }
        public DateTime PostedAtUtc { get; set; } = DateTime.UtcNow;
        public string PostedBy { get; set; } = string.Empty;
        public string Narrative { get; set; } = string.Empty;
        public string? CounterpartyVaultId { get; set; }
        public string? ExternalReference { get; set; }
        public string Hash { get; set; } = string.Empty;
        public string? PreviousPostingHash { get; set; }
    }

    /// <summary>
    /// Type of posting operation.
    /// </summary>
    public enum PostingType
    {
        DEBIT,
        CREDIT,
        REVERSAL,
        ADJUSTMENT,
        FEE,
        INTEREST
    }

    /// <summary>
    /// Vault balance snapshot for reconciliation.
    /// </summary>
    public class VaultBalanceSnapshot
    {
        public string VaultId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public decimal LedgerBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal PendingDebits { get; set; }
        public decimal PendingCredits { get; set; }
        public decimal HeldAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime SnapshotAtUtc { get; set; } = DateTime.UtcNow;
        public string LastPostingId { get; set; } = string.Empty;
        public string BalanceHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// Sentinel observer alert for posting delays and drift.
    /// </summary>
    public class SentinelObserverAlert
    {
        public long Id { get; set; }
        public string AlertId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public SentinelObserverMode Mode { get; set; }
        public SentinelAlertType AlertType { get; set; }
        public string Description { get; set; } = string.Empty;
        public decimal? DriftAmount { get; set; }
        public TimeSpan? PostingDelay { get; set; }
        public DateTime DetectedAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? ResolvedAtUtc { get; set; }
        public string? ResolvedBy { get; set; }
        public string? Resolution { get; set; }
        public bool IsActive { get; set; } = true;
        public int EscalationLevel { get; set; } = 0;
        public Dictionary<string, object> Evidence { get; set; } = new();
    }

    /// <summary>
    /// Types of Sentinel observer alerts.
    /// </summary>
    public enum SentinelAlertType
    {
        POSTING_DELAY,
        LEDGER_DRIFT,
        BALANCE_MISMATCH,
        EPOCH_INCONSISTENCY,
        UNAUTHORIZED_POSTING,
        LIMIT_BREACH,
        COMPLIANCE_VIOLATION
    }

    /// <summary>
    /// Request to transition activation state.
    /// </summary>
    public class ActivationTransitionRequest
    {
        public string EpochId { get; set; } = string.Empty;
        public ActivationState TargetState { get; set; }
        public string TransitionedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public bool RequireHumanAck { get; set; } = true;
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of activation state transition.
    /// </summary>
    public class ActivationTransitionResult
    {
        public bool Success { get; set; }
        public string ActivationId { get; set; } = string.Empty;
        public ActivationState PreviousState { get; set; }
        public ActivationState CurrentState { get; set; }
        public DateTime TransitionedAtUtc { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Request to post a debit or credit to a vault.
    /// </summary>
    public class VaultPostingRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public PostingType Type { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string Narrative { get; set; } = string.Empty;
        public string PostedBy { get; set; } = string.Empty;
        public string? CounterpartyVaultId { get; set; }
        public string? ExternalReference { get; set; }
        public List<string>? RequiredSigners { get; set; }
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of vault posting operation.
    /// </summary>
    public class VaultPostingResult
    {
        public bool Success { get; set; }
        public string PostingId { get; set; } = string.Empty;
        public PostingAdmissibility Admissibility { get; set; }
        public decimal BalanceBefore { get; set; }
        public decimal BalanceAfter { get; set; }
        public DateTime PostedAtUtc { get; set; }
        public string PostingHash { get; set; } = string.Empty;
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Request to reconcile vault balances.
    /// </summary>
    public class BalanceReconciliationRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public decimal ExpectedBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public string ReconciliationSource { get; set; } = string.Empty;
        public DateTime AsOfDateUtc { get; set; }
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of balance reconciliation.
    /// </summary>
    public class BalanceReconciliationResult
    {
        public bool IsReconciled { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public decimal LedgerBalance { get; set; }
        public decimal ExpectedBalance { get; set; }
        public decimal Difference { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime ReconciledAtUtc { get; set; }
        public List<ReconciliationDiscrepancy> Discrepancies { get; set; } = new();
    }

    /// <summary>
    /// Individual discrepancy found during reconciliation.
    /// </summary>
    public class ReconciliationDiscrepancy
    {
        public string DiscrepancyId { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? RelatedPostingId { get; set; }
        public string? RelatedTransactionId { get; set; }
    }

    /// <summary>
    /// Sentinel observer configuration.
    /// </summary>
    public class SentinelObserverConfig
    {
        public TimeSpan PostingDelayThreshold { get; set; } = TimeSpan.FromMinutes(30);
        public decimal LedgerDriftThreshold { get; set; } = 0.01m;
        public int EscalationIntervalMinutes { get; set; } = 60;
        public int MaxEscalationLevel { get; set; } = 5;
        public bool AutoEscalate { get; set; } = true;
        public List<string> NotificationRecipients { get; set; } = new();
    }

    /// <summary>
    /// Activation state transition audit log.
    /// </summary>
    public class ActivationAuditLog
    {
        public long Id { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string ActivationId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public ActivationState? FromState { get; set; }
        public ActivationState? ToState { get; set; }
        public string OperatorId { get; set; } = string.Empty;
        public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
        public string Details { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public string? PreviousAuditHash { get; set; }
    }
}
