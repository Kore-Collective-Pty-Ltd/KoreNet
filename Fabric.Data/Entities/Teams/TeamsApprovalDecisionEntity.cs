using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Entity for Teams approval decisions.
    /// Records individual approval/rejection decisions from approvers.
    /// Per KoreNet Teams Integration specification.
    /// </summary>
    [Table("teams_approval_decision", Schema = "teams")]
    [Index(nameof(ApprovalId), Name = "IX_teams_approval_decision_approval")]
    [Index(nameof(ActorAadId), Name = "IX_teams_approval_decision_actor")]
    [Index(nameof(ActorGroup), nameof(Decision), Name = "IX_teams_approval_decision_group_decision")]
    public class TeamsApprovalDecisionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("approval_id")]
        public Guid ApprovalId { get; set; }

        [Required]
        [Column("actor_aad_id")]
        [MaxLength(128)]
        public string ActorAadId { get; set; } = string.Empty;

        [Required]
        [Column("actor_display_name")]
        [MaxLength(256)]
        public string ActorDisplayName { get; set; } = string.Empty;

        [Required]
        [Column("actor_group")]
        [MaxLength(128)]
        public string ActorGroup { get; set; } = string.Empty;

        [Required]
        [Column("decision")]
        public int Decision { get; set; }

        [Column("reason")]
        [MaxLength(1024)]
        public string? Reason { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Required]
        [Column("timestamp")]
        public DateTime Timestamp { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        // Navigation property
        [ForeignKey(nameof(ApprovalId))]
        public virtual TeamsApprovalEntity? Approval { get; set; }
    }

    /// <summary>
    /// Teams approval decision values.
    /// </summary>
    public static class TeamsApprovalDecision
    {
        public const int APPROVE = 1;
        public const int REJECT = 2;
    }
}
