using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Entity for Teams audit log entries.
    /// Records all actions taken through Teams integration.
    /// Per KoreNet Teams Integration specification.
    /// </summary>
    [Table("teams_audit_log", Schema = "teams")]
    [Index(nameof(CaseId), nameof(Timestamp), Name = "IX_teams_audit_log_case_timestamp")]
    [Index(nameof(CorrelationId), Name = "IX_teams_audit_log_correlation")]
    [Index(nameof(ActorAadId), nameof(Timestamp), Name = "IX_teams_audit_log_actor_timestamp")]
    [Index(nameof(Action), nameof(Timestamp), Name = "IX_teams_audit_log_action_timestamp")]
    [Index(nameof(Success), nameof(Timestamp), Name = "IX_teams_audit_log_success_timestamp")]
    public class TeamsAuditLogEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Column("case_id")]
        public Guid? CaseId { get; set; }

        [Column("actor_aad_id")]
        [MaxLength(128)]
        public string? ActorAadId { get; set; }

        [Column("actor_display_name")]
        [MaxLength(256)]
        public string? ActorDisplayName { get; set; }

        [Column("actor_role")]
        [MaxLength(64)]
        public string? ActorRole { get; set; }

        [Required]
        [Column("action")]
        [MaxLength(128)]
        public string Action { get; set; } = string.Empty;

        [Column("action_category")]
        [MaxLength(64)]
        public string? ActionCategory { get; set; }

        [Column("payload_json")]
        public string? PayloadJson { get; set; }

        [Column("response_json")]
        public string? ResponseJson { get; set; }

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        [Required]
        [Column("success")]
        public bool Success { get; set; }

        [Column("error")]
        public string? Error { get; set; }

        [Column("error_code")]
        [MaxLength(64)]
        public string? ErrorCode { get; set; }

        [Column("duration_ms")]
        public int? DurationMs { get; set; }

        [Column("source_ip")]
        [MaxLength(64)]
        public string? SourceIp { get; set; }

        [Column("user_agent")]
        [MaxLength(512)]
        public string? UserAgent { get; set; }

        [Column("teams_channel_id")]
        [MaxLength(128)]
        public string? TeamsChannelId { get; set; }

        [Column("teams_message_id")]
        [MaxLength(128)]
        public string? TeamsMessageId { get; set; }

        [Required]
        [Column("timestamp")]
        public DateTime Timestamp { get; set; }

        // Navigation property
        [ForeignKey(nameof(CaseId))]
        public virtual TeamsCaseEntity? Case { get; set; }
    }

    /// <summary>
    /// Teams audit action categories.
    /// </summary>
    public static class TeamsAuditActionCategories
    {
        public const string CASE = "CASE";
        public const string TRACE = "TRACE";
        public const string ESCALATION = "ESCALATION";
        public const string APPROVAL = "APPROVAL";
        public const string EXECUTION = "EXECUTION";
        public const string MESSAGE = "MESSAGE";
        public const string CARD = "CARD";
        public const string RBAC = "RBAC";
        public const string SYSTEM = "SYSTEM";
    }
}
