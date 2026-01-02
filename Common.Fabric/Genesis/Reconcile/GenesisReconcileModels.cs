using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Common.Fabric.Genesis.Reconcile
{
    /// <summary>
    /// Execution mode for Genesis Reconcile operations.
    /// </summary>
    public enum GenesisReconcileMode
    {
        DRY_RUN,
        EXECUTE
    }

    /// <summary>
    /// Transaction classification status for reconciliation.
    /// </summary>
    public enum TransactionClassification
    {
        COMPLETED,
        INCOMPLETE_ACK,
        INCOMPLETE_OPS_NOTIFY,
        STUCK_PENDING,
        DATA_REQUIRED
    }

    /// <summary>
    /// Phase of the Genesis Reconcile trigger execution.
    /// </summary>
    public enum GenesisReconcilePhase
    {
        PREP,
        DRY_RUN_REPORT,
        HUMAN_ACK_GATE,
        ENQUEUE_JOBS,
        POST_RUN
    }

    /// <summary>
    /// Scope type for targeting transactions.
    /// </summary>
    public enum TargetScopeType
    {
        ALL,
        BANK,
        RANGE,
        TAG
    }

    /// <summary>
    /// Configuration for Genesis Reconcile operations.
    /// </summary>
    public class GenesisReconcileConfig
    {
        public const string ConfigSection = "GenesisReconcile";

        public string GenesisMode { get; set; } = "RECONCILE";
        public string ResendPolicy { get; set; } = "INCOMPLETE_ONLY";
        public bool NoRecredit { get; set; } = true;
        public bool PreserveRefs { get; set; } = true;
        public bool OpsNotify { get; set; } = true;
        public bool IdempotencyRequired { get; set; } = true;
        public bool HumanAckRequired { get; set; } = true;
        public int MaxBatchSize { get; set; } = 250;
        public int MaxRetries { get; set; } = 5;
        public int InitialBackoffMs { get; set; } = 1000;
        public double BackoffMultiplier { get; set; } = 2.0;
        public string ServiceBusTopic { get; set; } = "korenet.genesis.reconcile";
        public string ServiceBusSubscription { get; set; } = "sentinel.genesis.reconcile.worker";
        public string AuditStoragePath { get; set; } = "gbcc_audit/genesis_runs";
    }

    /// <summary>
    /// Request payload for Genesis Reconcile trigger.
    /// </summary>
    public class GenesisReconcileRequest
    {
        public string Environment { get; set; } = "prod";
        public TargetScope TargetScope { get; set; } = new();
        public TimeWindow? TimeWindow { get; set; }
        public decimal MinAmount { get; set; } = 0;
        public List<string>? CurrencyFilter { get; set; }
        public GenesisReconcileMode Mode { get; set; } = GenesisReconcileMode.DRY_RUN;
        public bool RequireHumanAck { get; set; } = true;
        public bool NotifyOps { get; set; } = true;
        public OpsDestinations OpsDestinations { get; set; } = new();
        public int MaxBatchSize { get; set; } = 250;
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Target scope for transaction selection.
    /// </summary>
    public class TargetScope
    {
        public TargetScopeType Type { get; set; } = TargetScopeType.ALL;
        public string? BankCode { get; set; }
        public string? RangeFrom { get; set; }
        public string? RangeTo { get; set; }
        public string? Tag { get; set; }

        public override string ToString()
        {
            return Type switch
            {
                TargetScopeType.ALL => "ALL",
                TargetScopeType.BANK => $"BANK:{BankCode}",
                TargetScopeType.RANGE => $"RANGE:{RangeFrom}-{RangeTo}",
                TargetScopeType.TAG => $"TAG:{Tag}",
                _ => "UNKNOWN"
            };
        }
    }

    /// <summary>
    /// Time window for filtering transactions.
    /// </summary>
    public class TimeWindow
    {
        public DateTime? Start { get; set; }
        public DateTime? End { get; set; }
    }

    /// <summary>
    /// Destinations for ops notifications.
    /// </summary>
    public class OpsDestinations
    {
        public List<string> Emails { get; set; } = new() { "ops@korenet.cloud" };
        public string? TeamsChannel { get; set; }
        public List<string>? WebhookUrls { get; set; }
    }

    /// <summary>
    /// Transaction record from CoreLedger/KoreLedger join.
    /// </summary>
    public class ReconcileTransaction
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string? InternalRef { get; set; }
        public string? Hash { get; set; }
        public string BankCode { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? CoreLedgerStatus { get; set; }
        public string? KoreLedgerStatus { get; set; }
        public bool HasBankAck { get; set; }
        public bool HasOpsNotification { get; set; }
        public string? WorkflowStage { get; set; }
        public TransactionClassification Classification { get; set; }
        public string? ClassificationReason { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Action to be taken for a transaction during reconciliation.
    /// </summary>
    public class ReconcileAction
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string TransactionId { get; set; } = string.Empty;
        public string ActionType { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string? InternalRef { get; set; }
        public string? PreservedHash { get; set; }
        public Dictionary<string, object> Payload { get; set; } = new();
        public int Priority { get; set; } = 0;
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Plan for reconciliation run.
    /// </summary>
    public class ReconcilePlan
    {
        public string RunId { get; set; } = string.Empty;
        public string Environment { get; set; } = string.Empty;
        public TargetScope Scope { get; set; } = new();
        public GenesisReconcileMode Mode { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public int TotalTransactions { get; set; }
        public int CompletedCount { get; set; }
        public int IncompleteAckCount { get; set; }
        public int IncompleteOpsNotifyCount { get; set; }
        public int StuckPendingCount { get; set; }
        public int DataRequiredCount { get; set; }
        public List<ReconcileAction> Actions { get; set; } = new();
        public List<ReconcileTransaction> Exceptions { get; set; } = new();
        public Dictionary<string, int> BankBreakdown { get; set; } = new();
        public string ConfigHash { get; set; } = string.Empty;
    }

    /// <summary>
    /// Run header for audit trail.
    /// </summary>
    public class GenesisReconcileRunHeader
    {
        public string RunId { get; set; } = string.Empty;
        public string Environment { get; set; } = string.Empty;
        public GenesisReconcileMode Mode { get; set; }
        public TargetScope Scope { get; set; } = new();
        public TimeWindow? TimeWindow { get; set; }
        public decimal MinAmount { get; set; }
        public List<string>? CurrencyFilter { get; set; }
        public bool RequireHumanAck { get; set; }
        public bool NotifyOps { get; set; }
        public int MaxBatchSize { get; set; }
        public string ConfigHash { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; } = DateTime.UtcNow;
        public string InitiatedBy { get; set; } = string.Empty;
        public string? CorrelationId { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Human acknowledgment request.
    /// </summary>
    public class HumanAckRequest
    {
        public string RunId { get; set; } = string.Empty;
        public string Environment { get; set; } = string.Empty;
        public TargetScope Scope { get; set; } = new();
        public int TotalActions { get; set; }
        public int CompletedSkipped { get; set; }
        public int IncompleteAckCount { get; set; }
        public int IncompleteOpsNotifyCount { get; set; }
        public int StuckPendingCount { get; set; }
        public int DataRequiredCount { get; set; }
        public List<BankImpactSummary> TopBanksImpacted { get; set; } = new();
        public bool NoRecreditConfirmed { get; set; } = true;
        public bool IncompleteOnlyConfirmed { get; set; } = true;
        public bool PreserveRefsConfirmed { get; set; } = true;
        public string RequiredAckPhrase { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
    }

    /// <summary>
    /// Bank impact summary for ACK display.
    /// </summary>
    public class BankImpactSummary
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public int TransactionCount { get; set; }
        public decimal TotalAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
    }

    /// <summary>
    /// Human acknowledgment response.
    /// </summary>
    public class HumanAckResponse
    {
        public string RunId { get; set; } = string.Empty;
        public string AckPhrase { get; set; } = string.Empty;
        public string AcknowledgedBy { get; set; } = string.Empty;
        public DateTime AcknowledgedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Result of human ACK validation.
    /// </summary>
    public class HumanAckValidationResult
    {
        public bool IsValid { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
    }

    /// <summary>
    /// Job message for Service Bus queue.
    /// </summary>
    public class GenesisReconcileJobMessage
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string RunId { get; set; } = string.Empty;
        public string Environment { get; set; } = string.Empty;
        public List<ReconcileAction> Actions { get; set; } = new();
        public int BatchNumber { get; set; }
        public int TotalBatches { get; set; }
        public DateTime EnqueuedAt { get; set; } = DateTime.UtcNow;
        public int RetryCount { get; set; } = 0;
        public string IdempotencyKey { get; set; } = string.Empty;
    }

    /// <summary>
    /// Result of a single action execution.
    /// </summary>
    public class ActionExecutionResult
    {
        public string ActionId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
        public DateTime ExecutedAt { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> ResultData { get; set; } = new();
    }

    /// <summary>
    /// Result of job execution.
    /// </summary>
    public class JobExecutionResult
    {
        public string JobId { get; set; } = string.Empty;
        public string RunId { get; set; } = string.Empty;
        public int BatchNumber { get; set; }
        public int TotalActions { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public int SkippedCount { get; set; }
        public List<ActionExecutionResult> ActionResults { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
    }

    /// <summary>
    /// System completion certificate for a reconcile run.
    /// </summary>
    public class GenesisReconcileCompletionCertificate
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string RunId { get; set; } = string.Empty;
        public string ConfigHash { get; set; } = string.Empty;
        public string Environment { get; set; } = string.Empty;
        public TargetScope Scope { get; set; } = new();
        public GenesisReconcileMode Mode { get; set; }
        public ReconcileTotals Totals { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public List<string> CorrelationIds { get; set; } = new();
        public string? HumanAckBy { get; set; }
        public DateTime? HumanAckAt { get; set; }
        public string LickSignature { get; set; } = string.Empty;
        public string? LickVerificationHash { get; set; }
        public bool IsValid { get; set; } = true;
    }

    /// <summary>
    /// Totals for completion certificate.
    /// </summary>
    public class ReconcileTotals
    {
        public int TotalTransactions { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public int SkippedCount { get; set; }
        public int CompletedSkipped { get; set; }
        public int DataRequiredSkipped { get; set; }
        public Dictionary<string, int> ByClassification { get; set; } = new();
        public Dictionary<string, int> ByBank { get; set; } = new();
    }

    /// <summary>
    /// Result of Genesis Reconcile trigger execution.
    /// </summary>
    public class GenesisReconcileTriggerResult
    {
        public string RunId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public GenesisReconcilePhase Phase { get; set; }
        public GenesisReconcileMode Mode { get; set; }
        public string? ErrorMessage { get; set; }
        public string? ErrorCode { get; set; }
        public ReconcilePlan? Plan { get; set; }
        public HumanAckRequest? AckRequest { get; set; }
        public GenesisReconcileCompletionCertificate? Certificate { get; set; }
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
        public string AuditPath { get; set; } = string.Empty;
    }

    /// <summary>
    /// KRPT trigger payload for Genesis Reconcile.
    /// </summary>
    public class KRPTGenesisReconcileTrigger
    {
        public const string TriggerType = "KRPT.Sentinel.GenesisReconcile.v1";
        public const string TriggerId = "KRPT_SENTINEL_GENESIS_RECONCILE";

        public string TriggerTypeValue { get; set; } = TriggerType;
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public GenesisReconcileRequest Request { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
        public string LickTimestamp { get; set; } = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
        public string SignerId { get; set; } = string.Empty;
        public string? CallbackUrl { get; set; }
        public int Priority { get; set; } = 1;
    }

    /// <summary>
    /// Logic App webhook payload for Genesis Reconcile.
    /// </summary>
    public class LogicAppWebhookPayload
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string WebhookSecret { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public GenesisReconcileRequest Request { get; set; } = new();
        public string? CallbackUrl { get; set; }
    }

    /// <summary>
    /// Ops notification message.
    /// </summary>
    public class OpsNotificationMessage
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string RunId { get; set; } = string.Empty;
        public string NotificationType { get; set; } = string.Empty;
        public string Subject { get; set; } = string.Empty;
        public string Body { get; set; } = string.Empty;
        public OpsDestinations Destinations { get; set; } = new();
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? SentAt { get; set; }
        public bool Success { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Kill switch status.
    /// </summary>
    public class KillSwitchStatus
    {
        public bool IsEnabled { get; set; }
        public string? Reason { get; set; }
        public DateTime? EnabledAt { get; set; }
        public string? EnabledBy { get; set; }
    }
}
