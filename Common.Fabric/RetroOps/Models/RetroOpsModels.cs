using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Common.Fabric.RetroOps.Models
{
    public class RetroOpsRunConfig
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string Environment { get; set; } = "prod";
        public DateTime FromDate { get; set; } = DateTime.MinValue;
        public DateTime ToDate { get; set; } = DateTime.UtcNow;
        public bool ReplayOverride { get; set; } = false;
        public bool TwoPersonEnabled { get; set; } = false;
        public bool ArmOnly { get; set; } = false;
        public string? ExecuteRunId { get; set; }
        public bool FailFast { get; set; } = false;
        public string OperatorId { get; set; } = string.Empty;
        public string OperatorRole { get; set; } = string.Empty;
        public string? ApproverId { get; set; }
        public int ReplaySafeWindowDays { get; set; } = 7;
        public string OutputDirectory { get; set; } = "/var/korenet/retro-ops";
        public Dictionary<string, object> AdditionalConfig { get; set; } = new();
    }

    public class RetroOpsTransaction
    {
        public string TxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public DateTime OriginalReleaseTs { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string VisibilityStatus { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string OriginatorAccount { get; set; } = string.Empty;
        public string OriginatorName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class RetroOpsReceipt
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string RunId { get; set; } = string.Empty;
        public string TxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public DateTime OriginalReleaseTs { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Stage { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;
        public string ReceiptHash { get; set; } = string.Empty;
        public Dictionary<string, object> StageResults { get; set; } = new();
        public List<string> Errors { get; set; } = new();
    }

    public class RetroOpsRunSummary
    {
        public string RunId { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Status { get; set; } = "pending";
        public int ScannedCount { get; set; }
        public int QualifiedCount { get; set; }
        public int ReconciledCount { get; set; }
        public int SkippedSettledCount { get; set; }
        public int SkippedAlreadyExecutedCount { get; set; }
        public int ExceptionCount { get; set; }
        public decimal TotalAmountProcessed { get; set; }
        public string MasterHash { get; set; } = string.Empty;
        public string MasterSignature { get; set; } = string.Empty;
        public string SigningKeyId { get; set; } = string.Empty;
        public string OperatorId { get; set; } = string.Empty;
        public string? ApproverId { get; set; }
        public string ConfigHash { get; set; } = string.Empty;
        public Dictionary<string, int> StageMetrics { get; set; } = new();
        public Dictionary<string, double> LatencyMetrics { get; set; } = new();
        public List<string> ArtifactPaths { get; set; } = new();
    }

    public class IdempotencyRecord
    {
        public string Key { get; set; } = string.Empty;
        public string CompletionHash { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
        public string RunId { get; set; } = string.Empty;
        public bool IsComplete { get; set; }
    }

    public class DlqMessage
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string RunId { get; set; } = string.Empty;
        public string TxId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Stage { get; set; } = string.Empty;
        public string ReasonCode { get; set; } = string.Empty;
        public string ReasonMessage { get; set; } = string.Empty;
        public string CorrelationId { get; set; } = string.Empty;
        public int RetryCount { get; set; }
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public Dictionary<string, object> Context { get; set; } = new();
        public string? ExceptionType { get; set; }
        public string? StackTrace { get; set; }
    }

    public class OpsRunRecord
    {
        public string RunId { get; set; } = string.Empty;
        public string ConfigHash { get; set; } = string.Empty;
        public string OperatorId { get; set; } = string.Empty;
        public string? ApproverId { get; set; }
        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
        public DateTime? ArmedAt { get; set; }
        public DateTime? ExecutedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string Status { get; set; } = "pending";
        public string Environment { get; set; } = string.Empty;
        public string ConfigJson { get; set; } = string.Empty;
    }

    public class OpsRunApproval
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
        public string RunId { get; set; } = string.Empty;
        public string ConfigHash { get; set; } = string.Empty;
        public string ApproverId { get; set; } = string.Empty;
        public DateTime ApprovedAt { get; set; } = DateTime.UtcNow;
        public string ApprovalType { get; set; } = "execute";
    }

    public class ThrottleConfig
    {
        public int CoreLedgerRps { get; set; } = 50;
        public int TreasuryMirrorRps { get; set; } = 10;
        public int BankFacingIndexRps { get; set; } = 2;
        public int CoreLedgerMaxConcurrency { get; set; } = 20;
        public int TreasuryMirrorMaxConcurrency { get; set; } = 5;
        public int BankFacingIndexMaxConcurrency { get; set; } = 2;
    }

    public class ResilienceConfig
    {
        public int MaxRetries { get; set; } = 1;
        public int InitialBackoffMs { get; set; } = 1000;
        public int MaxBackoffMs { get; set; } = 30000;
        public double BackoffMultiplier { get; set; } = 2.0;
        public int TimeoutMs { get; set; } = 30000;
        public int CircuitBreakerThreshold { get; set; } = 5;
        public int CircuitBreakerDurationMs { get; set; } = 60000;
        public int CircuitBreakerSamplingDurationMs { get; set; } = 30000;
    }

    public class WatchdogConfig
    {
        public bool Enabled { get; set; } = true;
        public int IntervalMinutes { get; set; } = 10;
        public int AgeThresholdMinutes { get; set; } = 15;
        public int MaxAttemptsPerDay { get; set; } = 3;
    }

    public class AlertConfig
    {
        public double ExceptionRateThreshold { get; set; } = 0.1;
        public bool AppInsightsEnabled { get; set; } = true;
        public bool EmailEnabled { get; set; } = false;
        public bool TeamsEnabled { get; set; } = false;
        public string? TeamsWebhookUrl { get; set; }
        public string? EmailRecipients { get; set; }
    }

    public enum RetroOpsStage
    {
        AcquireLock,
        Reconcile,
        RebroadcastCore,
        RebroadcastTreasury,
        RebroadcastBank,
        ReceiptWrite,
        PdfRender,
        ZipBundle
    }

    public enum ConnectorType
    {
        CoreLedger,
        TreasuryMirror,
        BankFacingIndex
    }

    public class ConnectorResult
    {
        public bool Success { get; set; }
        public string ConnectorType { get; set; } = string.Empty;
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public Dictionary<string, object> Data { get; set; } = new();
        public long LatencyMs { get; set; }
    }
}
