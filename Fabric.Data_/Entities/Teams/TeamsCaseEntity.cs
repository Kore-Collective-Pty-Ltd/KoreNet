using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Entity for Teams case tracking.
    /// Represents a case thread in Microsoft Teams for payment operations.
    /// Per KoreNet Teams Integration specification.
    /// </summary>
    [Table("teams_case", Schema = "teams")]
    [Index(nameof(KoreId), Name = "IX_teams_case_kore_id")]
    [Index(nameof(Uetr), Name = "IX_teams_case_uetr")]
    [Index(nameof(Trn), Name = "IX_teams_case_trn")]
    [Index(nameof(Bank), nameof(State), Name = "IX_teams_case_bank_state")]
    [Index(nameof(TeamsChannelId), nameof(TeamsMessageId), Name = "IX_teams_case_channel_message")]
    [Index(nameof(State), nameof(CreatedAt), Name = "IX_teams_case_state_created")]
    public class TeamsCaseEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("kore_id")]
        public Guid KoreId { get; set; }

        [Column("uetr")]
        public Guid? Uetr { get; set; }

        [Column("trn")]
        [MaxLength(64)]
        public string? Trn { get; set; }

        [Required]
        [Column("bank")]
        [MaxLength(64)]
        public string Bank { get; set; } = string.Empty;

        [Required]
        [Column("severity")]
        public int Severity { get; set; } = 1;

        [Required]
        [Column("state")]
        public int State { get; set; } = 0;

        [Column("current_milestone")]
        [MaxLength(32)]
        public string? CurrentMilestone { get; set; }

        [Required]
        [Column("teams_team_id")]
        [MaxLength(128)]
        public string TeamsTeamId { get; set; } = string.Empty;

        [Required]
        [Column("teams_channel_id")]
        [MaxLength(128)]
        public string TeamsChannelId { get; set; } = string.Empty;

        [Column("teams_message_id")]
        [MaxLength(128)]
        public string? TeamsMessageId { get; set; }

        [Column("teams_web_url")]
        [MaxLength(1024)]
        public string? TeamsWebUrl { get; set; }

        [Column("amount")]
        [Precision(18, 4)]
        public decimal Amount { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string Currency { get; set; } = "ZAR";

        [Column("human_summary")]
        [MaxLength(2000)]
        public string? HumanSummary { get; set; }

        [Column("next_action")]
        [MaxLength(500)]
        public string? NextAction { get; set; }

        [Column("pack_url")]
        [MaxLength(1024)]
        public string? PackUrl { get; set; }

        [Column("case_url")]
        [MaxLength(1024)]
        public string? CaseUrl { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("event_type")]
        [MaxLength(64)]
        public string? EventType { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        [Column("resolved_by")]
        [MaxLength(256)]
        public string? ResolvedBy { get; set; }

        [Column("resolution_proof")]
        [MaxLength(1024)]
        public string? ResolutionProof { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>
    /// Teams case state values.
    /// </summary>
    public static class TeamsCaseStates
    {
        public const int OPEN = 0;
        public const int AWAITING_TRACE = 1;
        public const int AWAITING_APPROVAL = 2;
        public const int APPROVED = 3;
        public const int EXECUTING = 4;
        public const int RESOLVED = 5;
        public const int REJECTED = 6;
        public const int EXPIRED = 7;
        public const int CANCELLED = 8;
    }

    /// <summary>
    /// Teams case severity values.
    /// </summary>
    public static class TeamsCaseSeverity
    {
        public const int INFO = 0;
        public const int WARN = 1;
        public const int CRITICAL = 2;
    }
}
