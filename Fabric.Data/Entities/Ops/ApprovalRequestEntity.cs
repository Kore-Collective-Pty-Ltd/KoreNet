using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for approval requests.
    /// Tracks multi-step approval workflows.
    /// Per Section D of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("approval_request", Schema = "ops")]
    public class ApprovalRequestEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("approval_request_id")]
        [MaxLength(100)]
        public string ApprovalRequestId { get; set; } = string.Empty;

        [Column("kore_id")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("transaction_id")]
        [MaxLength(100)]
        public string? TransactionId { get; set; }

        [Column("case_id")]
        public Guid? CaseId { get; set; }

        [Column("freeze_id")]
        public Guid? FreezeId { get; set; }

        [Required]
        [Column("approval_type")]
        [MaxLength(50)]
        public string ApprovalType { get; set; } = string.Empty;

        [Required]
        [Column("approval_reason")]
        [MaxLength(2000)]
        public string ApprovalReason { get; set; } = string.Empty;

        [Required]
        [Column("requested_by_user_id")]
        [MaxLength(100)]
        public string RequestedByUserId { get; set; } = string.Empty;

        [Required]
        [Column("requested_by_user_name")]
        [MaxLength(255)]
        public string RequestedByUserName { get; set; } = string.Empty;

        [Column("requested_by_role")]
        [MaxLength(100)]
        public string? RequestedByRole { get; set; }

        [Required]
        [Column("requested_at")]
        public DateTime RequestedAt { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(20)]
        public string Status { get; set; } = "PENDING";

        [Required]
        [Column("current_step")]
        public int CurrentStep { get; set; } = 1;

        [Required]
        [Column("total_steps")]
        public int TotalSteps { get; set; } = 1;

        [Required]
        [Column("approval_chain_json")]
        public string ApprovalChainJson { get; set; } = "[]";

        [Required]
        [Column("expires_at")]
        public DateTime ExpiresAt { get; set; }

        [Column("expired")]
        public bool Expired { get; set; } = false;

        [Column("expired_at")]
        public DateTime? ExpiredAt { get; set; }

        [Required]
        [Column("priority")]
        [MaxLength(20)]
        public string Priority { get; set; } = "NORMAL";

        [Column("amount")]
        [Precision(18, 4)]
        public decimal? Amount { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        [Required]
        [Column("context_hash")]
        [MaxLength(128)]
        public string ContextHash { get; set; } = string.Empty;

        [Column("context_json")]
        public string? ContextJson { get; set; }

        [Column("supporting_documents_json")]
        public string? SupportingDocumentsJson { get; set; }

        [Column("final_approver_user_id")]
        [MaxLength(100)]
        public string? FinalApproverUserId { get; set; }

        [Column("final_approver_user_name")]
        [MaxLength(255)]
        public string? FinalApproverUserName { get; set; }

        [Column("final_approver_role")]
        [MaxLength(100)]
        public string? FinalApproverRole { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("final_approval_hash")]
        [MaxLength(128)]
        public string? FinalApprovalHash { get; set; }

        [Column("rejection_reason")]
        [MaxLength(2000)]
        public string? RejectionReason { get; set; }

        [Column("rejection_category")]
        [MaxLength(50)]
        public string? RejectionCategory { get; set; }

        [Column("can_resubmit")]
        public bool CanResubmit { get; set; } = false;

        [Column("resubmit_requirements_json")]
        public string? ResubmitRequirementsJson { get; set; }

        [Column("conditions_json")]
        public string? ConditionsJson { get; set; }

        [Column("effective_from")]
        public DateTime? EffectiveFrom { get; set; }

        [Column("effective_until")]
        public DateTime? EffectiveUntil { get; set; }

        [Column("comments")]
        [MaxLength(2000)]
        public string? Comments { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Approval request status values.
    /// </summary>
    public static class ApprovalRequestStatus
    {
        public const string PENDING = "PENDING";
        public const string IN_PROGRESS = "IN_PROGRESS";
        public const string APPROVED = "APPROVED";
        public const string REJECTED = "REJECTED";
        public const string EXPIRED = "EXPIRED";
        public const string CANCELLED = "CANCELLED";
    }

    /// <summary>
    /// Approval types.
    /// </summary>
    public static class ApprovalTypes
    {
        public const string FREEZE = "FREEZE";
        public const string KILL_SWITCH = "KILL_SWITCH";
        public const string RELEASE = "RELEASE";
        public const string MISMATCH_RESOLUTION = "MISMATCH_RESOLUTION";
        public const string BENEFICIARY_CHANGE = "BENEFICIARY_CHANGE";
        public const string HIGH_VALUE_TRANSFER = "HIGH_VALUE_TRANSFER";
        public const string MANUAL_OVERRIDE = "MANUAL_OVERRIDE";
        public const string ESCALATION = "ESCALATION";
    }
}
