using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace PaymentFinality.Module.Entities
{
    /// <summary>
    /// Immutable audit trail for payment finality state transitions.
    /// Every state change is recorded with full evidence for regulatory audit,
    /// litigation discovery, and forensic accounting.
    /// </summary>
    [Table("payment_finality_transition", Schema = "finality")]
    [Index(nameof(PaymentFinalityId))]
    [Index(nameof(TransitionedAt))]
    [Index(nameof(ToState))]
    [Index(nameof(CorrelationId))]
    public class PaymentFinalityTransitionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the payment finality record</summary>
        [Required]
        [Column("payment_finality_id")]
        public Guid PaymentFinalityId { get; set; }

        /// <summary>KoreNet transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Correlation ID for distributed tracing</summary>
        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        /// <summary>State before the transition</summary>
        [Required]
        [Column("from_state")]
        [MaxLength(50)]
        public string FromState { get; set; } = string.Empty;

        /// <summary>State after the transition</summary>
        [Required]
        [Column("to_state")]
        [MaxLength(50)]
        public string ToState { get; set; } = string.Empty;

        /// <summary>What triggered this transition</summary>
        [Required]
        [Column("trigger")]
        [MaxLength(100)]
        public string Trigger { get; set; } = string.Empty;

        /// <summary>Timestamp of the transition</summary>
        [Required]
        [Column("transitioned_at")]
        public DateTime TransitionedAt { get; set; }

        /// <summary>Actor that caused the transition (system/module/user)</summary>
        [Required]
        [Column("actor")]
        [MaxLength(255)]
        public string Actor { get; set; } = "SYSTEM";

        /// <summary>Actor type: SYSTEM, USER, SENTINEL, RECONCILER</summary>
        [Column("actor_type")]
        [MaxLength(30)]
        public string ActorType { get; set; } = "SYSTEM";

        #region Evidence

        /// <summary>Settlement artifact reference (MT202, IMAD, etc.)</summary>
        [Column("settlement_artifact_ref")]
        [MaxLength(255)]
        public string? SettlementArtifactRef { get; set; }

        /// <summary>Settlement artifact type</summary>
        [Column("settlement_artifact_type")]
        [MaxLength(50)]
        public string? SettlementArtifactType { get; set; }

        /// <summary>GL posting reference</summary>
        [Column("gl_posting_ref")]
        [MaxLength(100)]
        public string? GLPostingRef { get; set; }

        /// <summary>Sub-ledger posting reference</summary>
        [Column("subledger_posting_ref")]
        [MaxLength(100)]
        public string? SubledgerPostingRef { get; set; }

        /// <summary>Reconciliation reference</summary>
        [Column("reconciliation_ref")]
        [MaxLength(100)]
        public string? ReconciliationRef { get; set; }

        /// <summary>Evidence references as JSON array</summary>
        [Column("evidence_refs", TypeName = "jsonb")]
        public string? EvidenceRefs { get; set; }

        /// <summary>SHA-256 hash of evidence for integrity</summary>
        [Column("evidence_hash")]
        [MaxLength(64)]
        public string? EvidenceHash { get; set; }

        #endregion

        #region Validation

        /// <summary>Whether the transition was validated</summary>
        [Column("validated")]
        public bool Validated { get; set; } = false;

        /// <summary>Validation timestamp</summary>
        [Column("validated_at")]
        public DateTime? ValidatedAt { get; set; }

        /// <summary>Validation result: PASSED, FAILED, SKIPPED</summary>
        [Column("validation_result")]
        [MaxLength(20)]
        public string? ValidationResult { get; set; }

        /// <summary>Validation errors as JSON array</summary>
        [Column("validation_errors", TypeName = "jsonb")]
        public string? ValidationErrors { get; set; }

        #endregion

        #region LICK Signature

        /// <summary>LICK signature ID if this was a verified action</summary>
        [Column("lick_signature_id")]
        public Guid? LickSignatureId { get; set; }

        /// <summary>LICK signature hash</summary>
        [Column("lick_signature_hash")]
        [MaxLength(128)]
        public string? LickSignatureHash { get; set; }

        /// <summary>LICK signature timestamp</summary>
        [Column("lick_signature_at")]
        public DateTime? LickSignatureAt { get; set; }

        #endregion

        /// <summary>Additional context/reason for the transition</summary>
        [Column("reason")]
        [MaxLength(500)]
        public string? Reason { get; set; }

        /// <summary>Transition reason (alias for service compatibility)</summary>
        [Column("transition_reason")]
        [MaxLength(500)]
        public string? TransitionReason { get; set; }

        /// <summary>Who/what triggered this transition (alias for service compatibility)</summary>
        [Column("triggered_by")]
        [MaxLength(255)]
        public string? TriggeredBy { get; set; }

        /// <summary>Evidence as JSON (alias for service compatibility)</summary>
        [Column("evidence_json", TypeName = "jsonb")]
        public string? EvidenceJson { get; set; }

        /// <summary>Audit hash for integrity verification</summary>
        [Column("audit_hash")]
        [MaxLength(128)]
        public string? AuditHash { get; set; }

        /// <summary>Additional metadata as JSON</summary>
        [Column("metadata_json", TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>Navigation property to PaymentFinality</summary>
        [ForeignKey(nameof(PaymentFinalityId))]
        public virtual PaymentFinalityEntity? PaymentFinality { get; set; }
    }

    /// <summary>
    /// Transition triggers for the finality state machine.
    /// </summary>
    public static class FinalityTransitionTriggers
    {
        public const string INSTRUCTION_RECEIVED = "INSTRUCTION_RECEIVED";
        public const string PROCESSOR_ACK = "PROCESSOR_ACK";
        public const string INTERBANK_SETTLEMENT_CONFIRMED = "INTERBANK_SETTLEMENT_CONFIRMED";
        public const string NOSTRO_CREDIT_CONFIRMED = "NOSTRO_CREDIT_CONFIRMED";
        public const string TREASURY_BOOKING_COMPLETED = "TREASURY_BOOKING_COMPLETED";
        public const string GL_POSTING_COMPLETED = "GL_POSTING_COMPLETED";
        public const string SUBLEDGER_POSTING_COMPLETED = "SUBLEDGER_POSTING_COMPLETED";
        public const string RECONCILIATION_COMPLETED = "RECONCILIATION_COMPLETED";
        public const string ECONOMIC_FINALITY_ACHIEVED = "ECONOMIC_FINALITY_ACHIEVED";
        public const string MANUAL_OVERRIDE = "MANUAL_OVERRIDE";
        public const string SENTINEL_ESCALATION = "SENTINEL_ESCALATION";
        public const string SLA_BREACH = "SLA_BREACH";
    }

    /// <summary>
    /// Actor types for transition audit.
    /// </summary>
    public static class FinalityActorTypes
    {
        public const string SYSTEM = "SYSTEM";
        public const string USER = "USER";
        public const string SENTINEL = "SENTINEL";
        public const string RECONCILER = "RECONCILER";
        public const string TREASURY = "TREASURY";
        public const string COMPLIANCE = "COMPLIANCE";
    }
}
