using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

namespace Common.Fabric.Genesis.Liquidity
{
    /// <summary>
    /// Phase 4: Liquidity Enablement Models
    /// Provides liquidity state flags, bank-vault mirroring, and drift detection.
    /// </summary>

    /// <summary>
    /// Liquidity state flags for fund visibility and availability.
    /// </summary>
    [Flags]
    public enum LiquidityStateFlags
    {
        NONE = 0,
        VISIBLE = 1,
        POSTED = 2,
        SPENDABLE = 4,
        RESTRICTED = 8,
        HELD = 16,
        PENDING_RELEASE = 32,
        COMPLIANCE_BLOCKED = 64,
        SOFT_LOCKED = 128
    }

    /// <summary>
    /// Liquidity state record tracking fund visibility.
    /// </summary>
    public class LiquidityStateRecord
    {
        public long Id { get; set; }
        public string StateId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public LiquidityStateFlags Flags { get; set; } = LiquidityStateFlags.NONE;
        public decimal TotalBalance { get; set; }
        public decimal VisibleBalance { get; set; }
        public decimal PostedBalance { get; set; }
        public decimal SpendableBalance { get; set; }
        public decimal RestrictedBalance { get; set; }
        public decimal HeldBalance { get; set; }
        public string Currency { get; set; } = "USD";
        public DateTime StateAsOfUtc { get; set; } = DateTime.UtcNow;
        public DateTime LastUpdatedUtc { get; set; } = DateTime.UtcNow;
        public string LastUpdatedBy { get; set; } = string.Empty;
        public string StateHash { get; set; } = string.Empty;
        public string? PreviousStateHash { get; set; }
    }

    /// <summary>
    /// Bank-Vault mirror record for synchronization.
    /// </summary>
    public class BankVaultMirrorRecord
    {
        public long Id { get; set; }
        public string MirrorId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public decimal VaultBalance { get; set; }
        public decimal BankBalance { get; set; }
        public decimal Drift { get; set; }
        public string Currency { get; set; } = "USD";
        public MirrorSyncStatus SyncStatus { get; set; } = MirrorSyncStatus.PENDING;
        public DateTime VaultBalanceAsOf { get; set; }
        public DateTime BankBalanceAsOf { get; set; }
        public DateTime LastSyncAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? NextScheduledSyncUtc { get; set; }
        public int ConsecutiveDriftCount { get; set; } = 0;
        public string? LastDriftAlertId { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    /// <summary>
    /// Mirror synchronization status.
    /// </summary>
    public enum MirrorSyncStatus
    {
        PENDING,
        SYNCED,
        DRIFT_DETECTED,
        DRIFT_ACKNOWLEDGED,
        DRIFT_RESOLVED,
        SYNC_FAILED,
        SUSPENDED
    }

    /// <summary>
    /// Drift detection record.
    /// </summary>
    public class DriftDetectionRecord
    {
        public long Id { get; set; }
        public string DriftId { get; set; } = string.Empty;
        public string MirrorId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public decimal VaultBalance { get; set; }
        public decimal BankBalance { get; set; }
        public decimal DriftAmount { get; set; }
        public decimal DriftPercentage { get; set; }
        public string Currency { get; set; } = "USD";
        public DriftType Type { get; set; }
        public DriftSeverity Severity { get; set; }
        public DateTime DetectedAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? ResolvedAtUtc { get; set; }
        public string? ResolvedBy { get; set; }
        public string? ResolutionNotes { get; set; }
        public bool IsActive { get; set; } = true;
        public int EscalationLevel { get; set; } = 0;
        public string? SentinelAlertId { get; set; }
        public Dictionary<string, object> Evidence { get; set; } = new();
    }

    /// <summary>
    /// Type of drift detected.
    /// </summary>
    public enum DriftType
    {
        VAULT_HIGHER,
        BANK_HIGHER,
        TIMING_DIFFERENCE,
        PENDING_TRANSACTION,
        UNKNOWN
    }

    /// <summary>
    /// Severity of drift.
    /// </summary>
    public enum DriftSeverity
    {
        LOW,
        MEDIUM,
        HIGH,
        CRITICAL
    }

    /// <summary>
    /// Sentinel active mode trigger for liquidity issues.
    /// </summary>
    public class SentinelActiveTrigger
    {
        public long Id { get; set; }
        public string TriggerId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public SentinelTriggerType TriggerType { get; set; }
        public string Description { get; set; } = string.Empty;
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public TimeSpan? Duration { get; set; }
        public DateTime TriggeredAtUtc { get; set; } = DateTime.UtcNow;
        public DateTime? AcknowledgedAtUtc { get; set; }
        public string? AcknowledgedBy { get; set; }
        public DateTime? ResolvedAtUtc { get; set; }
        public string? ResolvedBy { get; set; }
        public string? Resolution { get; set; }
        public bool IsActive { get; set; } = true;
        public int EscalationLevel { get; set; } = 0;
        public string? EscalationChain { get; set; }
        public Dictionary<string, object> Evidence { get; set; } = new();
        public string LickSignature { get; set; } = string.Empty;
    }

    /// <summary>
    /// Types of Sentinel active mode triggers.
    /// </summary>
    public enum SentinelTriggerType
    {
        NON_POSTING,
        SOFT_LOCK,
        AVAILABILITY_SUPPRESSION,
        BALANCE_FREEZE,
        COMPLIANCE_HOLD,
        UNAUTHORIZED_RESTRICTION,
        POSTING_DELAY_EXCEEDED,
        VISIBILITY_MISMATCH
    }

    /// <summary>
    /// Request to update liquidity state.
    /// </summary>
    public class UpdateLiquidityStateRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public LiquidityStateFlags NewFlags { get; set; }
        public decimal? VisibleBalance { get; set; }
        public decimal? PostedBalance { get; set; }
        public decimal? SpendableBalance { get; set; }
        public decimal? RestrictedBalance { get; set; }
        public string UpdatedBy { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of liquidity state update.
    /// </summary>
    public class UpdateLiquidityStateResult
    {
        public bool Success { get; set; }
        public string StateId { get; set; } = string.Empty;
        public LiquidityStateFlags PreviousFlags { get; set; }
        public LiquidityStateFlags CurrentFlags { get; set; }
        public DateTime UpdatedAtUtc { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public SentinelActiveTrigger? TriggeredAlert { get; set; }
    }

    /// <summary>
    /// Request to sync bank-vault mirror.
    /// </summary>
    public class SyncBankVaultMirrorRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string BankAccountId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public decimal BankBalance { get; set; }
        public DateTime BankBalanceAsOf { get; set; }
        public string SyncedBy { get; set; } = string.Empty;
        public string? CorrelationId { get; set; }
    }

    /// <summary>
    /// Result of bank-vault mirror sync.
    /// </summary>
    public class SyncBankVaultMirrorResult
    {
        public bool Success { get; set; }
        public string MirrorId { get; set; } = string.Empty;
        public MirrorSyncStatus SyncStatus { get; set; }
        public decimal VaultBalance { get; set; }
        public decimal BankBalance { get; set; }
        public decimal Drift { get; set; }
        public DriftDetectionRecord? DriftRecord { get; set; }
        public SentinelActiveTrigger? TriggeredAlert { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    /// <summary>
    /// Liquidity state transition audit log.
    /// </summary>
    public class LiquidityAuditLog
    {
        public long Id { get; set; }
        public string AuditId { get; set; } = string.Empty;
        public string StateId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public LiquidityStateFlags? FromFlags { get; set; }
        public LiquidityStateFlags? ToFlags { get; set; }
        public string OperatorId { get; set; } = string.Empty;
        public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
        public string Details { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public string? PreviousAuditHash { get; set; }
    }

    /// <summary>
    /// Drift detection configuration.
    /// </summary>
    public class DriftDetectionConfig
    {
        public decimal AbsoluteThreshold { get; set; } = 100.00m;
        public decimal PercentageThreshold { get; set; } = 0.01m;
        public int ConsecutiveDriftAlertThreshold { get; set; } = 3;
        public TimeSpan SyncInterval { get; set; } = TimeSpan.FromMinutes(15);
        public bool AutoEscalate { get; set; } = true;
        public int MaxEscalationLevel { get; set; } = 5;
        public List<string> NotificationRecipients { get; set; } = new();
    }
}
