using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Durable state of a KoreOne card-program human-approval gate
    /// (Gate A: BIN production go-live, Gate B: card activation). One row per
    /// gate kind and card program. The approval decision itself lives in the
    /// universal M365 approval engine; this row binds that decision to the exact
    /// readiness report, configuration SHA-256 and execution receipts.
    /// </summary>
    [Table("card_program_gate", Schema = "teams")]
    [Index(nameof(GateKind), nameof(ProgramId), IsUnique = true, Name = "UX_card_program_gate_kind_program")]
    [Index(nameof(ApprovalReference), Name = "IX_card_program_gate_approval_reference")]
    public class TeamsCardProgramGateEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>BIN_GO_LIVE or CARD_ACTIVATION.</summary>
        [Required]
        [Column("gate_kind")]
        [MaxLength(32)]
        public string GateKind { get; set; } = string.Empty;

        [Required]
        [Column("program_id")]
        [MaxLength(64)]
        public string ProgramId { get; set; } = string.Empty;

        /// <summary>NOT_EVALUATED, BLOCKED or READY.</summary>
        [Required]
        [Column("readiness_status")]
        [MaxLength(16)]
        public string ReadinessStatus { get; set; } = "NOT_EVALUATED";

        [Column("readiness_report_sha256")]
        [MaxLength(64)]
        public string? ReadinessReportSha256 { get; set; }

        /// <summary>Canonical JSON of the immutable readiness report.</summary>
        [Column("readiness_report_json")]
        public string? ReadinessReportJson { get; set; }

        [Column("evaluated_at")]
        public DateTime? EvaluatedAt { get; set; }

        /// <summary>Number of approval requests raised for this gate (dedup scope).</summary>
        [Required]
        [Column("attempt_number")]
        public int AttemptNumber { get; set; }

        [Column("approval_request_id")]
        public Guid? ApprovalRequestId { get; set; }

        [Column("approval_reference")]
        [MaxLength(32)]
        public string? ApprovalReference { get; set; }

        [Column("bound_configuration_id")]
        [MaxLength(128)]
        public string? BoundConfigurationId { get; set; }

        [Column("bound_configuration_sha256")]
        [MaxLength(64)]
        public string? BoundConfigurationSha256 { get; set; }

        /// <summary>SHA-256 of the configuration excluding the approved change scope.</summary>
        [Column("bound_scope_sha256")]
        [MaxLength(64)]
        public string? BoundScopeSha256 { get; set; }

        [Column("approved_change_scope_json")]
        public string? ApprovedChangeScopeJson { get; set; }

        [Column("bound_readiness_report_sha256")]
        [MaxLength(64)]
        public string? BoundReadinessReportSha256 { get; set; }

        /// <summary>NOT_REQUESTED, PENDING_APPROVAL, APPROVED, REJECTED, EXPIRED or CANCELLED.</summary>
        [Required]
        [Column("approval_state")]
        [MaxLength(24)]
        public string ApprovalState { get; set; } = "NOT_REQUESTED";

        [Column("approval_state_reason")]
        [MaxLength(512)]
        public string? ApprovalStateReason { get; set; }

        [Column("approval_requested_at")]
        public DateTime? ApprovalRequestedAt { get; set; }

        [Column("approval_expires_at")]
        public DateTime? ApprovalExpiresAt { get; set; }

        /// <summary>NOT_EXECUTED, EXECUTING, EXECUTED_UNVERIFIED, VERIFIED, COMPLETED_WITH_EXCEPTIONS or FAILED.</summary>
        [Required]
        [Column("execution_state")]
        [MaxLength(32)]
        public string ExecutionState { get; set; } = "NOT_EXECUTED";

        /// <summary>NOT_LIVE / LIVE (BIN) or NOT_ACTIVATED / PARTIALLY_ACTIVATED / ACTIVATED (cards).</summary>
        [Required]
        [Column("production_status")]
        [MaxLength(24)]
        public string ProductionStatus { get; set; } = "NOT_LIVE";

        [Column("execution_started_at")]
        public DateTime? ExecutionStartedAt { get; set; }

        [Column("execution_completed_at")]
        public DateTime? ExecutionCompletedAt { get; set; }

        /// <summary>Runtime receipts (deployment receipt or per-card processor receipts).</summary>
        [Column("execution_receipt_json")]
        public string? ExecutionReceiptJson { get; set; }

        /// <summary>Idempotency key bound when execution was claimed; reconciliation always reuses it.</summary>
        [Column("execution_idempotency_key")]
        [MaxLength(256)]
        public string? ExecutionIdempotencyKey { get; set; }

        /// <summary>Approval reference under which the execution instruction was sent.</summary>
        [Column("execution_approval_reference")]
        [MaxLength(32)]
        public string? ExecutionApprovalReference { get; set; }

        /// <summary>Configuration SHA-256 carried by the execution instruction.</summary>
        [Column("execution_configuration_sha256")]
        [MaxLength(64)]
        public string? ExecutionConfigurationSha256 { get; set; }

        [Required]
        [Column("last_correlation_id")]
        public Guid LastCorrelationId { get; set; }

        [Required]
        [Column("updated_at")]
        public DateTime UpdatedAt { get; set; }

        /// <summary>Optimistic concurrency token — a single writer may claim execution.</summary>
        [ConcurrencyCheck]
        [Column("version")]
        public int Version { get; set; }
    }
}
