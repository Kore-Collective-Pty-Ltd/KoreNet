using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Sentinel.Core.Models;

/// <summary>
/// Sentinel Live Monitor Blueprint Specification
/// Defines how Sentinel supervises the execution lifecycle (observe, alert, recover).
/// Operates as an oversight model for liquidity-movement operations.
/// </summary>
public class SentinelLiveMonitorConfig
{
    /// <summary>
    /// Operational mode for the Sentinel Live Monitor
    /// </summary>
    public SentinelMonitorMode Mode { get; set; } = SentinelMonitorMode.LiquidityMovementOversight;

    /// <summary>
    /// Whether monitoring is enabled (conceptual flag for blueprint compliance)
    /// </summary>
    public bool Monitor { get; set; } = true;

    /// <summary>
    /// Whether auto-recovery is enabled for detected issues
    /// </summary>
    public bool AutoRecover { get; set; } = true;

    /// <summary>
    /// Whether LICK (Liquidity Infrastructure Cryptographic Key) verification is required
    /// </summary>
    public bool LICKVerify { get; set; } = true;

    /// <summary>
    /// Whether KRPT (Kore Repair Protocol Technology) verification is required
    /// </summary>
    public bool KRPTVerify { get; set; } = true;

    /// <summary>
    /// Alert conditions that trigger notifications
    /// </summary>
    public List<AlertCondition> AlertOn { get; set; } = new()
    {
        AlertCondition.AUTH_CHAIN_STALE,
        AlertCondition.MIRROR_DRIFT_DETECTED,
        AlertCondition.DOWNSTREAM_NO_ACK,
        AlertCondition.POSTING_QUEUE_STALL
    };

    /// <summary>
    /// Evidence artifacts to collect during monitoring
    /// </summary>
    public List<EvidenceArtifactType> EvidenceArtifacts { get; set; } = new()
    {
        EvidenceArtifactType.AuthorityChainId,
        EvidenceArtifactType.ReconciliationManifestId,
        EvidenceArtifactType.TokenStatusSnapshot,
        EvidenceArtifactType.DownstreamAckBundle,
        EvidenceArtifactType.PostingReceiptsBundle
    };

    /// <summary>
    /// Monitoring interval in milliseconds
    /// </summary>
    public int MonitoringIntervalMs { get; set; } = 5000;

    /// <summary>
    /// Maximum retry attempts for auto-recovery
    /// </summary>
    public int MaxRecoveryAttempts { get; set; } = 3;

    /// <summary>
    /// Recovery cooldown period in seconds
    /// </summary>
    public int RecoveryCooldownSeconds { get; set; } = 30;

    /// <summary>
    /// Threshold for stale authority chain detection (in seconds)
    /// </summary>
    public int AuthChainStaleThresholdSeconds { get; set; } = 60;

    /// <summary>
    /// Threshold for mirror drift detection (in milliseconds)
    /// </summary>
    public int MirrorDriftThresholdMs { get; set; } = 1000;

    /// <summary>
    /// Timeout for downstream acknowledgment (in seconds)
    /// </summary>
    public int DownstreamAckTimeoutSeconds { get; set; } = 30;

    /// <summary>
    /// Threshold for posting queue stall detection (queue depth)
    /// </summary>
    public int PostingQueueStallThreshold { get; set; } = 100;
}

/// <summary>
/// Operational modes for Sentinel Live Monitor
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum SentinelMonitorMode
{
    /// <summary>
    /// Primary mode: Oversees liquidity movement operations
    /// </summary>
    LiquidityMovementOversight,

    /// <summary>
    /// Settlement oversight mode
    /// </summary>
    SettlementOversight,

    /// <summary>
    /// Compliance monitoring mode
    /// </summary>
    ComplianceOversight,

    /// <summary>
    /// Full system oversight mode
    /// </summary>
    FullSystemOversight,

    /// <summary>
    /// Read-only sweep mode (KRPT default)
    /// </summary>
    ReadOnlySweep,

    /// <summary>
    /// Active intervention mode
    /// </summary>
    ActiveIntervention
}

/// <summary>
/// Alert conditions that trigger Sentinel notifications
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum AlertCondition
{
    /// <summary>
    /// Authority chain has become stale (no recent updates)
    /// </summary>
    AUTH_CHAIN_STALE,

    /// <summary>
    /// Mirror drift detected between primary and replica systems
    /// </summary>
    MIRROR_DRIFT_DETECTED,

    /// <summary>
    /// Downstream system has not acknowledged a message
    /// </summary>
    DOWNSTREAM_NO_ACK,

    /// <summary>
    /// Posting queue has stalled (backlog exceeds threshold)
    /// </summary>
    POSTING_QUEUE_STALL,

    /// <summary>
    /// LICK signature verification failed
    /// </summary>
    LICK_VERIFY_FAILED,

    /// <summary>
    /// KRPT trigger validation failed
    /// </summary>
    KRPT_VERIFY_FAILED,

    /// <summary>
    /// Vault balance mismatch detected
    /// </summary>
    VAULT_BALANCE_MISMATCH,

    /// <summary>
    /// Settlement timeout exceeded
    /// </summary>
    SETTLEMENT_TIMEOUT,

    /// <summary>
    /// Compliance check failed
    /// </summary>
    COMPLIANCE_FAILURE,

    /// <summary>
    /// Multi-signature threshold not met
    /// </summary>
    MULTISIG_THRESHOLD_NOT_MET,

    /// <summary>
    /// ULL broadcast failure
    /// </summary>
    ULL_BROADCAST_FAILURE,

    /// <summary>
    /// Ledger reconciliation mismatch
    /// </summary>
    LEDGER_RECONCILIATION_MISMATCH,

    /// <summary>
    /// Token expiration imminent
    /// </summary>
    TOKEN_EXPIRATION_IMMINENT,

    /// <summary>
    /// Recovery attempt failed
    /// </summary>
    RECOVERY_FAILED
}

/// <summary>
/// Types of evidence artifacts collected during monitoring
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum EvidenceArtifactType
{
    /// <summary>
    /// Authority chain identifier for tracing authorization flow
    /// </summary>
    AuthorityChainId,

    /// <summary>
    /// Reconciliation manifest identifier for ledger verification
    /// </summary>
    ReconciliationManifestId,

    /// <summary>
    /// Snapshot of token status at time of event
    /// </summary>
    TokenStatusSnapshot,

    /// <summary>
    /// Bundle of downstream acknowledgments
    /// </summary>
    DownstreamAckBundle,

    /// <summary>
    /// Bundle of posting receipts
    /// </summary>
    PostingReceiptsBundle,

    /// <summary>
    /// LICK signature verification result
    /// </summary>
    LICKVerificationResult,

    /// <summary>
    /// KRPT trigger execution log
    /// </summary>
    KRPTExecutionLog,

    /// <summary>
    /// Vault state snapshot
    /// </summary>
    VaultStateSnapshot,

    /// <summary>
    /// Settlement trace bundle
    /// </summary>
    SettlementTraceBundle,

    /// <summary>
    /// Compliance verification bundle
    /// </summary>
    ComplianceVerificationBundle,

    /// <summary>
    /// Multi-signature collection
    /// </summary>
    MultiSignatureCollection,

    /// <summary>
    /// ULL broadcast confirmation
    /// </summary>
    ULLBroadcastConfirmation,

    /// <summary>
    /// Recovery action log
    /// </summary>
    RecoveryActionLog
}

/// <summary>
/// Represents the current state of the Sentinel Live Monitor
/// </summary>
public class SentinelMonitorState
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public SentinelMonitorMode CurrentMode { get; set; }
    public MonitorHealthStatus HealthStatus { get; set; } = MonitorHealthStatus.Healthy;
    public List<ActiveAlert> ActiveAlerts { get; set; } = new();
    public List<EvidenceArtifact> CollectedArtifacts { get; set; } = new();
    public RecoveryState? CurrentRecoveryState { get; set; }
    public MonitorMetrics Metrics { get; set; } = new();
    public AuthorityChainState AuthorityChain { get; set; } = new();
    public MirrorState MirrorState { get; set; } = new();
    public DownstreamState DownstreamState { get; set; } = new();
    public PostingQueueState PostingQueueState { get; set; } = new();
}

/// <summary>
/// Health status of the monitor
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum MonitorHealthStatus
{
    Healthy,
    Degraded,
    Critical,
    Recovering,
    Offline
}

/// <summary>
/// Represents an active alert in the system
/// </summary>
public class ActiveAlert
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public AlertCondition Condition { get; set; }
    public AlertSeverity Severity { get; set; }
    public DateTime RaisedAt { get; set; } = DateTime.UtcNow;
    public DateTime? AcknowledgedAt { get; set; }
    public string? AcknowledgedBy { get; set; }
    public DateTime? ResolvedAt { get; set; }
    public string? ResolvedBy { get; set; }
    public string Description { get; set; } = string.Empty;
    public Dictionary<string, object> Context { get; set; } = new();
    public List<string> AffectedSystems { get; set; } = new();
    public List<RecoveryAction> RecoveryActions { get; set; } = new();
    public string? CorrelationId { get; set; }
    public string? VaultId { get; set; }
    public string? TransactionId { get; set; }
    public string? SentinelOperatorId { get; set; }
}

/// <summary>
/// Alert severity levels
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum AlertSeverity
{
    Info,
    Warning,
    High,
    Critical,
    Emergency
}

/// <summary>
/// Represents an evidence artifact collected during monitoring
/// </summary>
public class EvidenceArtifact
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public EvidenceArtifactType Type { get; set; }
    public DateTime CollectedAt { get; set; } = DateTime.UtcNow;
    public string? CorrelationId { get; set; }
    public string? VaultId { get; set; }
    public string? TransactionId { get; set; }
    public string DataJson { get; set; } = "{}";
    public string? Hash { get; set; }
    public bool IsImmutable { get; set; } = true;
    public string? SignedBy { get; set; }
    public byte[]? Signature { get; set; }
    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// State of an ongoing recovery operation
/// </summary>
public class RecoveryState
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public AlertCondition TriggeringCondition { get; set; }
    public Guid? TriggeringAlertId { get; set; }
    public RecoveryStatus Status { get; set; } = RecoveryStatus.Initiated;
    public DateTime StartedAt { get; set; } = DateTime.UtcNow;
    public DateTime? CompletedAt { get; set; }
    public int AttemptNumber { get; set; } = 1;
    public int MaxAttempts { get; set; } = 3;
    public List<RecoveryAction> Actions { get; set; } = new();
    public string? ErrorMessage { get; set; }
    public Dictionary<string, object> Context { get; set; } = new();
}

/// <summary>
/// Recovery operation status
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum RecoveryStatus
{
    Initiated,
    InProgress,
    AwaitingConfirmation,
    Completed,
    Failed,
    Aborted,
    RolledBack
}

/// <summary>
/// Represents a recovery action taken by the system
/// </summary>
public class RecoveryAction
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public RecoveryActionType Type { get; set; }
    public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
    public bool Success { get; set; }
    public string Description { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
    public Dictionary<string, object> Parameters { get; set; } = new();
    public Dictionary<string, object> Result { get; set; } = new();
}

/// <summary>
/// Types of recovery actions
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum RecoveryActionType
{
    RefreshAuthorityChain,
    ResyncMirror,
    RetryDownstreamAck,
    FlushPostingQueue,
    RevalidateLICK,
    ReprocessKRPT,
    ReconcileVault,
    RetrySettlement,
    EscalateToOperator,
    TriggerManualReview,
    RollbackTransaction,
    ForceCommit,
    NotifyStakeholders,
    ActivateCircuitBreaker,
    DeactivateCircuitBreaker
}

/// <summary>
/// Monitoring metrics
/// </summary>
public class MonitorMetrics
{
    public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    public long TotalEventsProcessed { get; set; }
    public long TotalAlertsRaised { get; set; }
    public long TotalRecoveriesAttempted { get; set; }
    public long TotalRecoveriesSucceeded { get; set; }
    public long TotalRecoveriesFailed { get; set; }
    public double AverageRecoveryTimeMs { get; set; }
    public int CurrentQueueDepth { get; set; }
    public double SystemHealthScore { get; set; } = 100.0;
    public Dictionary<AlertCondition, int> AlertCountByCondition { get; set; } = new();
    public Dictionary<string, double> CustomMetrics { get; set; } = new();
}

/// <summary>
/// State of the authority chain
/// </summary>
public class AuthorityChainState
{
    public string ChainId { get; set; } = string.Empty;
    public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    public int ChainLength { get; set; }
    public string? HeadAuthority { get; set; }
    public string? TailAuthority { get; set; }
    public bool IsValid { get; set; } = true;
    public bool IsStale { get; set; }
    public List<AuthorityChainLink> Links { get; set; } = new();
}

/// <summary>
/// A link in the authority chain
/// </summary>
public class AuthorityChainLink
{
    public int Position { get; set; }
    public string Authority { get; set; } = string.Empty;
    public string Role { get; set; } = string.Empty;
    public DateTime AuthorizedAt { get; set; }
    public string? Signature { get; set; }
    public bool IsValid { get; set; } = true;
}

/// <summary>
/// State of mirror synchronization
/// </summary>
public class MirrorState
{
    public string PrimaryNodeId { get; set; } = string.Empty;
    public string ReplicaNodeId { get; set; } = string.Empty;
    public DateTime LastSyncAt { get; set; } = DateTime.UtcNow;
    public long PrimarySequence { get; set; }
    public long ReplicaSequence { get; set; }
    public long DriftMs { get; set; }
    public bool IsSynchronized { get; set; } = true;
    public bool DriftDetected { get; set; }
    public SyncStatus SyncStatus { get; set; } = SyncStatus.InSync;
}

/// <summary>
/// Synchronization status
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum SyncStatus
{
    InSync,
    Syncing,
    Drifted,
    Disconnected,
    Unknown
}

/// <summary>
/// State of downstream systems
/// </summary>
public class DownstreamState
{
    public List<DownstreamSystem> Systems { get; set; } = new();
    public int TotalSystems { get; set; }
    public int HealthySystems { get; set; }
    public int PendingAcks { get; set; }
    public DateTime LastCheckAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Represents a downstream system
/// </summary>
public class DownstreamSystem
{
    public string SystemId { get; set; } = string.Empty;
    public string SystemName { get; set; } = string.Empty;
    public DownstreamSystemStatus Status { get; set; } = DownstreamSystemStatus.Healthy;
    public DateTime LastAckAt { get; set; }
    public int PendingMessages { get; set; }
    public int FailedMessages { get; set; }
    public double ResponseTimeMs { get; set; }
}

/// <summary>
/// Downstream system status
/// </summary>
[JsonConverter(typeof(JsonStringEnumConverter))]
public enum DownstreamSystemStatus
{
    Healthy,
    Degraded,
    Unresponsive,
    Offline,
    Unknown
}

/// <summary>
/// State of the posting queue
/// </summary>
public class PostingQueueState
{
    public string QueueId { get; set; } = string.Empty;
    public int CurrentDepth { get; set; }
    public int MaxDepth { get; set; } = 1000;
    public int ProcessingRate { get; set; }
    public bool IsStalled { get; set; }
    public DateTime? StalledSince { get; set; }
    public DateTime LastProcessedAt { get; set; } = DateTime.UtcNow;
    public int PendingPostings { get; set; }
    public int FailedPostings { get; set; }
    public int SuccessfulPostings { get; set; }
}

/// <summary>
/// Request to observe a specific operation
/// </summary>
public class ObserveRequest
{
    public string OperationId { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public string? VaultId { get; set; }
    public string? TransactionId { get; set; }
    public string? CorrelationId { get; set; }
    public Dictionary<string, object> Context { get; set; } = new();
    public List<EvidenceArtifactType> RequiredArtifacts { get; set; } = new();
    public bool RequireLICKVerification { get; set; } = true;
    public bool RequireKRPTVerification { get; set; } = true;
}

/// <summary>
/// Result of an observation
/// </summary>
public class ObserveResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string OperationId { get; set; } = string.Empty;
    public DateTime ObservedAt { get; set; } = DateTime.UtcNow;
    public bool Success { get; set; }
    public List<ActiveAlert> DetectedAlerts { get; set; } = new();
    public List<EvidenceArtifact> CollectedArtifacts { get; set; } = new();
    public bool LICKVerified { get; set; }
    public bool KRPTVerified { get; set; }
    public string? ErrorMessage { get; set; }
    public Dictionary<string, object> Diagnostics { get; set; } = new();
}

/// <summary>
/// Request to trigger recovery for a specific condition
/// </summary>
public class RecoverRequest
{
    public AlertCondition Condition { get; set; }
    public Guid? AlertId { get; set; }
    public string? OperationId { get; set; }
    public string? VaultId { get; set; }
    public string? TransactionId { get; set; }
    public bool ForceRecovery { get; set; }
    public int? MaxAttempts { get; set; }
    public Dictionary<string, object> Parameters { get; set; } = new();
}

/// <summary>
/// Result of a recovery operation
/// </summary>
public class RecoverResult
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public AlertCondition Condition { get; set; }
    public RecoveryStatus Status { get; set; }
    public DateTime StartedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public bool Success { get; set; }
    public List<RecoveryAction> ActionsPerformed { get; set; } = new();
    public string? ErrorMessage { get; set; }
    public Dictionary<string, object> Result { get; set; } = new();
}
