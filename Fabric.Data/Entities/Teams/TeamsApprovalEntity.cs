using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Entity for Teams approval requests.
    /// Tracks dual-control approval workflows for release/execute actions.
    /// Per KoreNet Teams Integration specification.
    /// </summary>
    [Table("teams_approval", Schema = "teams")]
    [Index(nameof(CaseId), nameof(Status), Name = "IX_teams_approval_case_status")]
    [Index(nameof(Status), nameof(CreatedAt), Name = "IX_teams_approval_status_created")]
    [Index(nameof(ExpiresAt), Name = "IX_teams_approval_expires")]
    public class TeamsApprovalEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("case_id")]
        public Guid CaseId { get; set; }

        [Required]
        [Column("action_name")]
        [MaxLength(64)]
        public string ActionName { get; set; } = string.Empty;

        [Required]
        [Column("action_hash")]
        [MaxLength(128)]
        public string ActionHash { get; set; } = string.Empty;

        [Required]
        [Column("required_groups")]
        [MaxLength(1024)]
        public string RequiredGroups { get; set; } = string.Empty;

        [Required]
        [Column("status")]
        public int Status { get; set; } = 0;

        [Column("requested_by_aad_id")]
        [MaxLength(128)]
        public string? RequestedByAadId { get; set; }

        [Column("requested_by_display_name")]
        [MaxLength(256)]
        public string? RequestedByDisplayName { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("context_json")]
        public string? ContextJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("final_status_reason")]
        [MaxLength(1024)]
        public string? FinalStatusReason { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        // Navigation property
        [ForeignKey(nameof(CaseId))]
        public virtual TeamsCaseEntity? Case { get; set; }
    }

    /// <summary>
    /// Teams approval status values.
    /// </summary>
    public static class TeamsApprovalStatus
    {
        public const int PENDING = 0;
        public const int APPROVED = 1;
        public const int REJECTED = 2;
        public const int EXPIRED = 3;
        public const int CANCELLED = 4;
    }
}
