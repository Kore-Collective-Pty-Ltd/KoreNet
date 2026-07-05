using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities
{
    /// <summary>
    /// Entity for auditing Sentinel operator actions.
    /// Per 07-sentinel-operator-prune.md: Log all pruning actions in an AuditSentinelOperator table.
    /// Provides immutable audit trail for compliance and regulatory requirements.
    /// </summary>
    [Table("audit_sentinel_operators")]
    public class AuditSentinelOperatorEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("audit_id")]
        [MaxLength(100)]
        public string AuditId { get; set; } = string.Empty;

        [Required]
        [Column("prune_job_id")]
        [MaxLength(100)]
        public string PruneJobId { get; set; } = string.Empty;

        [Required]
        [Column("operator_id")]
        [MaxLength(100)]
        public string OperatorId { get; set; } = string.Empty;

        [Required]
        [Column("operator_name")]
        [MaxLength(255)]
        public string OperatorName { get; set; } = string.Empty;

        [Column("operator_email")]
        [MaxLength(255)]
        public string? OperatorEmail { get; set; }

        [Column("operator_type")]
        [MaxLength(50)]
        public string? OperatorType { get; set; }

        [Column("operator_role")]
        [MaxLength(100)]
        public string? OperatorRole { get; set; }

        [Required]
        [Column("action_type")]
        [MaxLength(50)]
        public string ActionType { get; set; } = string.Empty;

        [Column("previous_state_json")]
        public string? PreviousStateJson { get; set; }

        [Column("new_state_json")]
        public string? NewStateJson { get; set; }

        [Column("previous_is_active")]
        public bool? PreviousIsActive { get; set; }

        [Column("new_is_active")]
        public bool? NewIsActive { get; set; }

        [Column("previous_is_authorized")]
        public bool? PreviousIsAuthorized { get; set; }

        [Column("new_is_authorized")]
        public bool? NewIsAuthorized { get; set; }

        [Column("api_key_revoked")]
        public bool ApiKeyRevoked { get; set; } = false;

        [Column("access_token_revoked")]
        public bool AccessTokenRevoked { get; set; } = false;

        [Column("sentinel_role_disabled")]
        public bool SentinelRoleDisabled { get; set; } = false;

        [Required]
        [Column("reason")]
        [MaxLength(1000)]
        public string Reason { get; set; } = string.Empty;

        [Column("reason_category")]
        [MaxLength(50)]
        public string? ReasonCategory { get; set; }

        [Column("krpt_actions_reviewed")]
        public int KrptActionsReviewed { get; set; } = 0;

        [Column("krpt_anomalies_found")]
        public int KrptAnomaliesFound { get; set; } = 0;

        [Column("krpt_review_notes")]
        public string? KrptReviewNotes { get; set; }

        [Required]
        [Column("performed_by")]
        [MaxLength(100)]
        public string PerformedBy { get; set; } = string.Empty;

        [Column("performed_by_role")]
        [MaxLength(100)]
        public string? PerformedByRole { get; set; }

        [Column("approved_by")]
        [MaxLength(100)]
        public string? ApprovedBy { get; set; }

        [Column("approved_at")]
        public DateTime? ApprovedAt { get; set; }

        [Column("ceo_approval_required")]
        public bool CeoApprovalRequired { get; set; } = false;

        [Column("ceo_approved")]
        public bool? CeoApproved { get; set; }

        [Column("ceo_approved_by")]
        [MaxLength(100)]
        public string? CeoApprovedBy { get; set; }

        [Column("ceo_approved_at")]
        public DateTime? CeoApprovedAt { get; set; }

        [Required]
        [Column("success")]
        public bool Success { get; set; }

        [Column("error_message")]
        [MaxLength(2000)]
        public string? ErrorMessage { get; set; }

        [Column("is_dry_run")]
        public bool IsDryRun { get; set; } = false;

        [Column("metadata")]
        public string? Metadata { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }
}
