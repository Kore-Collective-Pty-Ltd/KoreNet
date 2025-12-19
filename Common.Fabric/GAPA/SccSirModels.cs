using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// System Clearance Certificate (SCC) Entity
    /// Issued when PATCH_GAPA_FINAL_RELEASE returns terminal success with all conditions met:
    /// - governance=RELEASED, attribution=CUSTOMER_AVAILABLE, posting=POSTED_REALTIME
    /// - acknowledgement=ACKNOWLEDGED, fundState.visible=true, available=true, spendable=true
    /// - constraints.utilisationCap=NONE, complianceHold=NONE, creditAuthority=SATISFIED
    /// 
    /// This entity is IMMUTABLE - no update/delete operations are permitted.
    /// Version: 7.7.77.7.7
    /// </summary>
    [Table("system_clearance_certificates")]
    public class SystemClearanceCertificateEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>
        /// Deterministic certificate ID: SCC-GAPA-{base32(sha256(globalOperationId|ledgerId|accountId|issuedAt))}
        /// </summary>
        [Required]
        [Column("certificate_id")]
        [MaxLength(100)]
        public string CertificateId { get; set; } = string.Empty;

        [Required]
        [Column("global_operation_id")]
        [MaxLength(100)]
        public string GlobalOperationId { get; set; } = string.Empty;

        [Required]
        [Column("ledger_id")]
        [MaxLength(100)]
        public string LedgerId { get; set; } = string.Empty;

        [Required]
        [Column("account_id")]
        [MaxLength(100)]
        public string AccountId { get; set; } = string.Empty;

        [Column("vault_id")]
        [MaxLength(34)]
        public string? VaultId { get; set; }

        [Column("kore_id")]
        [MaxLength(34)]
        public string? KoreId { get; set; }

        [Column("uetr")]
        [MaxLength(36)]
        public string? Uetr { get; set; }

        [Column("currency")]
        [MaxLength(10)]
        public string? Currency { get; set; }

        [Column("region")]
        [MaxLength(50)]
        public string? Region { get; set; }

        [Column("correspondent")]
        [MaxLength(100)]
        public string? Correspondent { get; set; }

        [Required]
        [Column("idempotency_key")]
        [MaxLength(100)]
        public string IdempotencyKey { get; set; } = string.Empty;

        [Required]
        [Column("governance_status")]
        [MaxLength(50)]
        public string GovernanceStatus { get; set; } = "RELEASED";

        [Required]
        [Column("attribution_status")]
        [MaxLength(50)]
        public string AttributionStatus { get; set; } = "CUSTOMER_AVAILABLE";

        [Required]
        [Column("posting_status")]
        [MaxLength(50)]
        public string PostingStatus { get; set; } = "POSTED_REALTIME";

        [Required]
        [Column("acknowledgement_status")]
        [MaxLength(50)]
        public string AcknowledgementStatus { get; set; } = "ACKNOWLEDGED";

        [Required]
        [Column("fund_state_visible")]
        public bool FundStateVisible { get; set; } = true;

        [Required]
        [Column("fund_state_available")]
        public bool FundStateAvailable { get; set; } = true;

        [Required]
        [Column("fund_state_spendable")]
        public bool FundStateSpendable { get; set; } = true;

        [Required]
        [Column("utilisation_cap")]
        [MaxLength(50)]
        public string UtilisationCap { get; set; } = "NONE";

        [Required]
        [Column("compliance_hold")]
        [MaxLength(50)]
        public string ComplianceHold { get; set; } = "NONE";

        [Required]
        [Column("credit_authority")]
        [MaxLength(50)]
        public string CreditAuthority { get; set; } = "SATISFIED";

        [Required]
        [Column("evidence_pack_hash")]
        [MaxLength(128)]
        public string EvidencePackHash { get; set; } = string.Empty;

        [Required]
        [Column("ledger_snapshot_hash")]
        [MaxLength(128)]
        public string LedgerSnapshotHash { get; set; } = string.Empty;

        [Required]
        [Column("ops_ack_hash")]
        [MaxLength(128)]
        public string OpsAckHash { get; set; } = string.Empty;

        [Required]
        [Column("final_confirmation_hash")]
        [MaxLength(128)]
        public string FinalConfirmationHash { get; set; } = string.Empty;

        [Required]
        [Column("system_signature")]
        [MaxLength(512)]
        public string SystemSignature { get; set; } = string.Empty;

        [Required]
        [Column("lick_signature")]
        [MaxLength(512)]
        public string LickSignature { get; set; } = string.Empty;

        [Required]
        [Column("sentinel_signature")]
        [MaxLength(512)]
        public string SentinelSignature { get; set; } = string.Empty;

        [Required]
        [Column("sealed")]
        public bool Sealed { get; set; } = true;

        [Required]
        [Column("sealed_at")]
        public DateTime SealedAt { get; set; }

        [Required]
        [Column("seal_method")]
        [MaxLength(50)]
        public string SealMethod { get; set; } = "HASH_CHAIN";

        [Column("evidence_pack_id")]
        [MaxLength(100)]
        public string? EvidencePackId { get; set; }

        [Column("evidence_pack_json")]
        public string? EvidencePackJson { get; set; }

        [Column("ledger_snapshot_json")]
        public string? LedgerSnapshotJson { get; set; }

        [Column("ops_ack_json")]
        public string? OpsAckJson { get; set; }

        [Column("canonical_json")]
        public string? CanonicalJson { get; set; }

        [Column("anchor_enabled")]
        public bool AnchorEnabled { get; set; } = false;

        [Column("anchor_tx_id")]
        [MaxLength(100)]
        public string? AnchorTxId { get; set; }

        [Column("anchor_block_ref")]
        [MaxLength(100)]
        public string? AnchorBlockRef { get; set; }

        [Column("anchor_network")]
        [MaxLength(50)]
        public string? AnchorNetwork { get; set; }

        [Column("anchor_timestamp")]
        public DateTime? AnchorTimestamp { get; set; }

        [Column("anchor_certificate_json")]
        public string? AnchorCertificateJson { get; set; }

        [Column("w3c_vc_json")]
        public string? W3cVcJson { get; set; }

        [Column("jws_detached")]
        public string? JwsDetached { get; set; }

        [Column("trace_id")]
        [MaxLength(100)]
        public string? TraceId { get; set; }

        [Column("directive_id")]
        [MaxLength(100)]
        public string? DirectiveId { get; set; }

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("issued_at")]
        public DateTime IssuedAt { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("invalidated")]
        public bool Invalidated { get; set; } = false;

        [Column("invalidation_record_id")]
        public Guid? InvalidationRecordId { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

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
    /// Terminal success state required for SCC issuance
    /// </summary>
    public class GapaTerminalSuccessState
    {
        public string GovernanceStatus { get; set; } = "RELEASED";
        public string AttributionStatus { get; set; } = "CUSTOMER_AVAILABLE";
        public string PostingStatus { get; set; } = "POSTED_REALTIME";
        public string AcknowledgementStatus { get; set; } = "ACKNOWLEDGED";
        public bool FundStateVisible { get; set; } = true;
        public bool FundStateAvailable { get; set; } = true;
        public bool FundStateSpendable { get; set; } = true;
        public string UtilisationCap { get; set; } = "NONE";
        public string ComplianceHold { get; set; } = "NONE";
        public string CreditAuthority { get; set; } = "SATISFIED";

        public bool IsTerminalSuccess()
        {
            return GovernanceStatus == "RELEASED" &&
                   AttributionStatus == "CUSTOMER_AVAILABLE" &&
                   PostingStatus == "POSTED_REALTIME" &&
                   AcknowledgementStatus == "ACKNOWLEDGED" &&
                   FundStateVisible &&
                   FundStateAvailable &&
                   FundStateSpendable &&
                   UtilisationCap == "NONE" &&
                   ComplianceHold == "NONE" &&
                   CreditAuthority == "SATISFIED";
        }
    }

    /// <summary>
    /// SCC issuance request
    /// </summary>
    public class SccIssuanceRequest
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string LedgerId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string? VaultId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Currency { get; set; }
        public string? Region { get; set; }
        public string? Correspondent { get; set; }
        public GapaTerminalSuccessState TerminalState { get; set; } = new();
        public string? EvidencePackJson { get; set; }
        public string? LedgerSnapshotJson { get; set; }
        public string? OpsAckJson { get; set; }
        public string? DirectiveId { get; set; }
        public string? TraceId { get; set; }
        public bool EnableChainAnchor { get; set; } = false;
    }

    /// <summary>
    /// SCC issuance result
    /// </summary>
    public class SccIssuanceResult
    {
        public bool Success { get; set; }
        public string CertificateId { get; set; } = string.Empty;
        public string GlobalOperationId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public string FinalConfirmationHash { get; set; } = string.Empty;
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
        public bool AlreadyIssued { get; set; }
        public SystemClearanceCertificateEntity? Certificate { get; set; }
        public DateTime IssuedAt { get; set; }
        public string? TraceId { get; set; }
    }

    /// <summary>
    /// SCC verification result
    /// </summary>
    public class SccVerificationResult
    {
        public bool Valid { get; set; }
        public string CertificateId { get; set; } = string.Empty;
        public bool SystemSignatureValid { get; set; }
        public bool LickSignatureValid { get; set; }
        public bool SentinelSignatureValid { get; set; }
        public bool HashChainValid { get; set; }
        public bool Sealed { get; set; }
        public bool Invalidated { get; set; }
        public string? InvalidationReason { get; set; }
        public string? ErrorMessage { get; set; }
        public DateTime VerifiedAt { get; set; }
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
