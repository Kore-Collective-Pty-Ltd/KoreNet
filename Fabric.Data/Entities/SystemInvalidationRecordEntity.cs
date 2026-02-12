using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// System Invalidation Record (SIR) Entity
    /// Emitted when Post-Release Watchdog detects regression after SCC issuance.
    /// References the original SCC certificateId and finalConfirmationHash.
    /// 
    /// This entity is IMMUTABLE and APPEND-ONLY - no update/delete operations are permitted.
    /// Version: 7.7.77.7.7
    /// </summary>
    [Table("system_invalidation_records")]
    public class SystemInvalidationRecordEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>
        /// Unique invalidation record ID: SIR-{timestamp}-{shortGuid}
        /// </summary>
        [Required]
        [Column("invalidation_id")]
        [MaxLength(100)]
        public string InvalidationId { get; set; } = string.Empty;

        /// <summary>
        /// Reference to the SCC being invalidated
        /// </summary>
        [Required]
        [Column("certificate_id")]
        [MaxLength(100)]
        public string CertificateId { get; set; } = string.Empty;

        /// <summary>
        /// Reference to the SCC entity
        /// </summary>
        [Column("certificate_entity_id")]
        public Guid? CertificateEntityId { get; set; }

        [Required]
        [Column("global_operation_id")]
        [MaxLength(100)]
        public string GlobalOperationId { get; set; } = string.Empty;

        /// <summary>
        /// The finalConfirmationHash from the original SCC
        /// </summary>
        [Required]
        [Column("original_confirmation_hash")]
        [MaxLength(128)]
        public string OriginalConfirmationHash { get; set; } = string.Empty;

        /// <summary>
        /// Reason code for invalidation
        /// </summary>
        [Required]
        [Column("reason_code")]
        [MaxLength(50)]
        public string ReasonCode { get; set; } = string.Empty;

        /// <summary>
        /// Human-readable description of the invalidation reason
        /// </summary>
        [Required]
        [Column("reason_description")]
        [MaxLength(1000)]
        public string ReasonDescription { get; set; } = string.Empty;

        /// <summary>
        /// Detailed information about the regression detected
        /// </summary>
        [Column("regression_details")]
        public string? RegressionDetails { get; set; }

        /// <summary>
        /// Previous value before regression (for delta tracking)
        /// </summary>
        [Column("previous_value")]
        [MaxLength(500)]
        public string? PreviousValue { get; set; }

        /// <summary>
        /// Current value after regression (for delta tracking)
        /// </summary>
        [Column("current_value")]
        [MaxLength(500)]
        public string? CurrentValue { get; set; }

        /// <summary>
        /// Field or component that regressed
        /// </summary>
        [Column("affected_field")]
        [MaxLength(100)]
        public string? AffectedField { get; set; }

        [Column("ledger_id")]
        [MaxLength(100)]
        public string? LedgerId { get; set; }

        [Column("account_id")]
        [MaxLength(100)]
        public string? AccountId { get; set; }

        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("kore_id")]
        [MaxLength(34)]
        public string? KoreId { get; set; }

        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        /// <summary>
        /// Hash of the invalidation record for integrity verification
        /// </summary>
        [Required]
        [Column("invalidation_hash")]
        [MaxLength(128)]
        public string InvalidationHash { get; set; } = string.Empty;

        /// <summary>
        /// System signature on the invalidation record
        /// </summary>
        [Required]
        [Column("system_signature")]
        [MaxLength(512)]
        public string SystemSignature { get; set; } = string.Empty;

        /// <summary>
        /// LICK signature on the invalidation record
        /// </summary>
        [Required]
        [Column("lick_signature")]
        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;

        /// <summary>
        /// Sentinel signature on the invalidation record
        /// </summary>
        [Required]
        [Column("sentinel_signature")]
        [MaxLength(512)]
        public string SentinelSignature { get; set; } = string.Empty;

        /// <summary>
        /// ID of the watchdog that detected the regression
        /// </summary>
        [Column("watchdog_id")]
        [MaxLength(100)]
        public string? WatchdogId { get; set; }

        /// <summary>
        /// Trace ID from the integrity monitor
        /// </summary>
        [Column("monitor_trace_id")]
        [MaxLength(100)]
        public string? MonitorTraceId { get; set; }

        /// <summary>
        /// Anomaly report JSON from the integrity monitor
        /// </summary>
        [Column("anomaly_report_json")]
        public string? AnomalyReportJson { get; set; }

        /// <summary>
        /// Delta report JSON from the integrity monitor
        /// </summary>
        [Column("delta_report_json")]
        public string? DeltaReportJson { get; set; }

        /// <summary>
        /// Whether the regression has been frozen
        /// </summary>
        [Column("regression_frozen")]
        public bool RegressionFrozen { get; set; } = true;

        /// <summary>
        /// Whether Sentinel has been alerted
        /// </summary>
        [Column("sentinel_alerted")]
        public bool SentinelAlerted { get; set; } = true;

        /// <summary>
        /// Whether human override is required to resolve
        /// </summary>
        [Column("requires_human_override")]
        public bool RequiresHumanOverride { get; set; } = true;

        /// <summary>
        /// Severity level of the invalidation
        /// </summary>
        [Required]
        [Column("severity")]
        [MaxLength(20)]
        public string Severity { get; set; } = "CRITICAL";

        /// <summary>
        /// Optional metadata JSON
        /// </summary>
        [Column("metadata")]
        public string? Metadata { get; set; }

        /// <summary>
        /// When the regression was detected
        /// </summary>
        [Required]
        [Column("detected_at")]
        public DateTime DetectedAt { get; set; }

        /// <summary>
        /// When the SIR was created
        /// </summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Reason codes for SIR invalidation
    /// </summary>
    public enum SirReasonCode
    {
        LEDGER_BUCKET_CHANGED,
        COMPLIANCE_FLAG_REINTRODUCED,
        UTILISATION_CAP_APPLIED,
        POSTING_REVERSED,
        CORRESPONDENT_REJECTED
    }

    /// <summary>
    /// Severity levels for SIR
    /// </summary>
    public enum SirSeverity
    {
        LOW,
        MEDIUM,
        HIGH,
        CRITICAL
    }

    /// <summary>
    /// Request to emit a SIR
    /// </summary>
    public class SirEmitRequest
    {
        public string CertificateId { get; set; } = string.Empty;
        public string GlobalOperationId { get; set; } = string.Empty;
        public string OriginalConfirmationHash { get; set; } = string.Empty;
        public SirReasonCode ReasonCode { get; set; }
        public string ReasonDescription { get; set; } = string.Empty;
        public string? RegressionDetails { get; set; }
        public string? PreviousValue { get; set; }
        public string? CurrentValue { get; set; }
        public string? AffectedField { get; set; }
        public string? LedgerId { get; set; }
        public string? AccountId { get; set; }
        public string? VaultId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? WatchdogId { get; set; }
        public string? MonitorTraceId { get; set; }
        public string? AnomalyReportJson { get; set; }
        public string? DeltaReportJson { get; set; }
        public SirSeverity Severity { get; set; } = SirSeverity.CRITICAL;
    }

    /// <summary>
    /// Result of SIR emission
    /// </summary>
    public class SirEmitResult
    {
        public bool Success { get; set; }
        public string InvalidationId { get; set; } = string.Empty;
        public string CertificateId { get; set; } = string.Empty;
        public string InvalidationHash { get; set; } = string.Empty;
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public SystemInvalidationRecordEntity? InvalidationRecord { get; set; }
        public DateTime EmittedAt { get; set; }
    }

    /// <summary>
    /// SIR verification result
    /// </summary>
    public class SirVerificationResult
    {
        public bool Valid { get; set; }
        public string InvalidationId { get; set; } = string.Empty;
        public bool SystemSignatureValid { get; set; }
        public bool LickSignatureValid { get; set; }
        public bool SentinelSignatureValid { get; set; }
        public bool HashValid { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime VerifiedAt { get; set; }
    }
}
