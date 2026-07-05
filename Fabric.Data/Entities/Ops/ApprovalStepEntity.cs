using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for individual approval steps.
    /// Tracks each step in a multi-step approval workflow.
    /// Per Section D of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("approval_step", Schema = "ops")]
    public class ApprovalStepEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("approval_request_id")]
        public Guid ApprovalRequestId { get; set; }

        [Required]
        [Column("step_number")]
        public int StepNumber { get; set; }

        [Required]
        [Column("required_role")]
        [MaxLength(50)]
        public string RequiredRole { get; set; } = string.Empty;

        [Column("required_user_id")]
        [MaxLength(100)]
        public string? RequiredUserId { get; set; }

        [Required]
        [Column("status")]
        [MaxLength(20)]
        public string Status { get; set; } = "PENDING";

        [Column("approver_user_id")]
        [MaxLength(100)]
        public string? ApproverUserId { get; set; }

        [Column("approver_user_name")]
        [MaxLength(255)]
        public string? ApproverUserName { get; set; }

        [Column("approver_role")]
        [MaxLength(100)]
        public string? ApproverRole { get; set; }

        [Column("processed_at")]
        public DateTime? ProcessedAt { get; set; }

        [Column("decision")]
        [MaxLength(20)]
        public string? Decision { get; set; }

        [Column("comments")]
        [MaxLength(2000)]
        public string? Comments { get; set; }

        [Column("signature_hash")]
        [MaxLength(128)]
        public string? SignatureHash { get; set; }

        [Column("delegation_from_user_id")]
        [MaxLength(100)]
        public string? DelegationFromUserId { get; set; }

        [Column("delegation_reason")]
        [MaxLength(500)]
        public string? DelegationReason { get; set; }

        [Column("skipped")]
        public bool Skipped { get; set; } = false;

        [Column("skip_reason")]
        [MaxLength(500)]
        public string? SkipReason { get; set; }

        [Column("reminder_sent")]
        public bool ReminderSent { get; set; } = false;

        [Column("reminder_sent_at")]
        public DateTime? ReminderSentAt { get; set; }

        [Column("reminder_count")]
        public int ReminderCount { get; set; } = 0;

        [Column("escalated")]
        public bool Escalated { get; set; } = false;

        [Column("escalated_at")]
        public DateTime? EscalatedAt { get; set; }

        [Column("escalated_to_user_id")]
        [MaxLength(100)]
        public string? EscalatedToUserId { get; set; }

        [Column("deadline")]
        public DateTime? Deadline { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [ForeignKey("ApprovalRequestId")]
        public virtual ApprovalRequestEntity? ApprovalRequest { get; set; }
    }

    /// <summary>
    /// Approval step status values.
    /// </summary>
    public static class ApprovalStepStatus
    {
        public const string PENDING = "PENDING";
        public const string APPROVED = "APPROVED";
        public const string REJECTED = "REJECTED";
        public const string SKIPPED = "SKIPPED";
        public const string ESCALATED = "ESCALATED";
    }

    /// <summary>
    /// Approval roles in the chain.
    /// </summary>
    public static class ApprovalRoles
    {
        public const string OPS = "OPS";
        public const string COMPLIANCE = "COMPLIANCE";
        public const string EXEC = "EXEC";
        public const string TREASURY = "TREASURY";
    }
}
