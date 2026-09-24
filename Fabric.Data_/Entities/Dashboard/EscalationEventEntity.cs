using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Dashboard
{
    /// <summary>
    /// Entity for escalation events in the dashboard.
    /// Tracks escalation events associated with transaction cases.
    /// Per Dashboard schema specification v1.0.
    /// </summary>
    [Table("escalation_event", Schema = "dashboard")]
    public class EscalationEventEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("event_id")]
        [MaxLength(100)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("timestamp")]
        public DateTime Timestamp { get; set; }

        [Required]
        [Column("tier")]
        public int Tier { get; set; }

        [Required]
        [Column("action")]
        [MaxLength(500)]
        public string Action { get; set; } = string.Empty;

        [Required]
        [Column("outcome")]
        [MaxLength(500)]
        public string Outcome { get; set; } = string.Empty;

        [Column("artifact_uri")]
        [MaxLength(500)]
        public string? ArtifactUri { get; set; }

        [Column("hash")]
        [MaxLength(128)]
        public string? Hash { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [ForeignKey("KoreId")]
        public virtual TransactionCaseEntity? TransactionCase { get; set; }
    }

    /// <summary>
    /// Common escalation actions.
    /// </summary>
    public static class EscalationActions
    {
        public const string TIER_UPGRADE = "TIER_UPGRADE";
        public const string CONTACT_BANK = "CONTACT_BANK";
        public const string COMPLIANCE_REVIEW = "COMPLIANCE_REVIEW";
        public const string MANUAL_INTERVENTION = "MANUAL_INTERVENTION";
        public const string SLA_BREACH_ALERT = "SLA_BREACH_ALERT";
        public const string EVIDENCE_PACK_GENERATED = "EVIDENCE_PACK_GENERATED";
        public const string REGULATOR_NOTIFICATION = "REGULATOR_NOTIFICATION";
        public const string CASE_CLOSED = "CASE_CLOSED";
    }

    /// <summary>
    /// Common escalation outcomes.
    /// </summary>
    public static class EscalationOutcomes
    {
        public const string SUCCESS = "SUCCESS";
        public const string PENDING = "PENDING";
        public const string FAILED = "FAILED";
        public const string AWAITING_RESPONSE = "AWAITING_RESPONSE";
        public const string RESOLVED = "RESOLVED";
        public const string ESCALATED = "ESCALATED";
    }
}
