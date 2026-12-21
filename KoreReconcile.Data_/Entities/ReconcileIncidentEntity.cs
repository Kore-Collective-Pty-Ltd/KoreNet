using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace KoreReconcile.Data.Entities
{
    /// <summary>
    /// Entity for tracking reconciliation incidents that require escalation or manual intervention.
    /// </summary>
    [Table("reconcile_incident", Schema = "reconcile")]
    [Index(nameof(TransactionId))]
    [Index(nameof(Severity))]
    [Index(nameof(Category))]
    [Index(nameof(Status))]
    [Index(nameof(EscalationTarget))]
    [Index(nameof(CreatedAt))]
    [Index(nameof(Status), nameof(Severity))]
    [Index(nameof(Status), nameof(CreatedAt))]
    public class ReconcileIncidentEntity
    {
        [Key]
        [Column("id")]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [Column("incident_id")]
        [MaxLength(50)]
        public string IncidentId { get; set; } = string.Empty;

        [Required]
        [Column("transaction_id")]
        public long TransactionId { get; set; }

        [Required]
        [Column("severity")]
        [MaxLength(20)]
        public string Severity { get; set; } = "MEDIUM";

        [Required]
        [Column("category")]
        [MaxLength(50)]
        public string Category { get; set; } = string.Empty;

        [Required]
        [Column("status")]
        [MaxLength(30)]
        public string Status { get; set; } = "OPEN";

        [Column("previous_status")]
        [MaxLength(30)]
        public string? PreviousStatus { get; set; }

        [Column("status_changed_at")]
        public DateTime? StatusChangedAt { get; set; }

        [Required]
        [Column("escalation_target")]
        [MaxLength(30)]
        public string EscalationTarget { get; set; } = string.Empty;

        [Column("escalation_target_bank_code")]
        [MaxLength(20)]
        public string? EscalationTargetBankCode { get; set; }

        [Column("escalation_target_bank_name")]
        [MaxLength(255)]
        public string? EscalationTargetBankName { get; set; }

        [Column("escalation_target_email")]
        [MaxLength(255)]
        public string? EscalationTargetEmail { get; set; }

        [Required]
        [Column("title")]
        [MaxLength(500)]
        public string Title { get; set; } = string.Empty;

        [Column("description")]
        [MaxLength(4000)]
        public string? Description { get; set; }

        [Column("instruction_payload_json")]
        public string? InstructionPayloadJson { get; set; }

        [Column("instruction_payload_version")]
        [MaxLength(20)]
        public string? InstructionPayloadVersion { get; set; }

        [Column("instruction_payload_generated_at")]
        public DateTime? InstructionPayloadGeneratedAt { get; set; }

        [Column("triggered_by_state")]
        [MaxLength(50)]
        public string? TriggeredByState { get; set; }

        [Column("triggered_by_event")]
        [MaxLength(50)]
        public string? TriggeredByEvent { get; set; }

        [Column("triggered_by_evidence_id")]
        public long? TriggeredByEvidenceId { get; set; }

        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        [Column("sla_breached_at")]
        public DateTime? SlaBreachedAt { get; set; }

        [Column("escalation_count")]
        public int EscalationCount { get; set; } = 0;

        [Column("last_escalation_at")]
        public DateTime? LastEscalationAt { get; set; }

        [Column("next_escalation_at")]
        public DateTime? NextEscalationAt { get; set; }

        [Column("escalation_sent")]
        public bool EscalationSent { get; set; } = false;

        [Column("escalation_sent_at")]
        public DateTime? EscalationSentAt { get; set; }

        [Column("escalation_channel")]
        [MaxLength(50)]
        public string? EscalationChannel { get; set; }

        [Column("escalation_delivery_status")]
        [MaxLength(30)]
        public string? EscalationDeliveryStatus { get; set; }

        [Column("escalation_delivery_error")]
        [MaxLength(1000)]
        public string? EscalationDeliveryError { get; set; }

        [Column("acknowledged")]
        public bool Acknowledged { get; set; } = false;

        [Column("acknowledged_at")]
        public DateTime? AcknowledgedAt { get; set; }

        [Column("acknowledged_by")]
        [MaxLength(100)]
        public string? AcknowledgedBy { get; set; }

        [Column("acknowledgment_notes")]
        [MaxLength(2000)]
        public string? AcknowledgmentNotes { get; set; }

        [Column("resolution_notes")]
        [MaxLength(4000)]
        public string? ResolutionNotes { get; set; }

        [Column("resolution_action")]
        [MaxLength(100)]
        public string? ResolutionAction { get; set; }

        [Column("resolution_evidence_id")]
        public long? ResolutionEvidenceId { get; set; }

        [Column("automation_paused")]
        public bool AutomationPaused { get; set; } = false;

        [Column("automation_paused_at")]
        public DateTime? AutomationPausedAt { get; set; }

        [Column("automation_resumed_at")]
        public DateTime? AutomationResumedAt { get; set; }

        [Column("duplicate_of_incident_id")]
        public long? DuplicateOfIncidentId { get; set; }

        [Column("related_incident_ids")]
        public long[]? RelatedIncidentIds { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("closed_at")]
        public DateTime? ClosedAt { get; set; }

        [Column("closed_by")]
        [MaxLength(100)]
        public string? ClosedBy { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        [ForeignKey(nameof(TransactionId))]
        public virtual ReconcileTransactionEntity? Transaction { get; set; }

        [ForeignKey(nameof(TriggeredByEvidenceId))]
        public virtual ReconcileEvidenceEntity? TriggeredByEvidence { get; set; }

        [ForeignKey(nameof(ResolutionEvidenceId))]
        public virtual ReconcileEvidenceEntity? ResolutionEvidence { get; set; }

        public virtual ICollection<ReconcileIncidentHistoryEntity> History { get; set; } = new List<ReconcileIncidentHistoryEntity>();
    }

    /// <summary>
    /// Incident severity levels.
    /// </summary>
    public static class IncidentSeverities
    {
        public const string LOW = "LOW";
        public const string MEDIUM = "MEDIUM";
        public const string HIGH = "HIGH";
        public const string CRITICAL = "CRITICAL";
    }

    /// <summary>
    /// Incident status values.
    /// </summary>
    public static class IncidentStatuses
    {
        public const string OPEN = "OPEN";
        public const string ACKNOWLEDGED = "ACKNOWLEDGED";
        public const string IN_PROGRESS = "IN_PROGRESS";
        public const string PENDING_RESOLUTION = "PENDING_RESOLUTION";
        public const string CLOSED = "CLOSED";
    }

    /// <summary>
    /// Incident categories.
    /// </summary>
    public static class IncidentCategoriesDb
    {
        public const string NOSTRO_NOT_RELEASED = "NOSTRO_NOT_RELEASED";
        public const string UETR_MISMATCH = "UETR_MISMATCH";
        public const string UETR_TRUNCATED = "UETR_TRUNCATED";
        public const string POSSIBLE_DUPLICATE = "POSSIBLE_DUPLICATE";
        public const string CORRESPONDENT_HOLD = "CORRESPONDENT_HOLD";
        public const string BENEFICIARY_NOT_CREDITED = "BENEFICIARY_NOT_CREDITED";
        public const string SLA_BREACH = "SLA_BREACH";
        public const string MANUAL_INTERVENTION_REQUIRED = "MANUAL_INTERVENTION_REQUIRED";
    }

    /// <summary>
    /// Escalation targets.
    /// </summary>
    public static class EscalationTargets
    {
        public const string SENDER = "SENDER";
        public const string CORRESPONDENT = "CORRESPONDENT";
        public const string BENEFICIARY = "BENEFICIARY";
        public const string INTERNAL = "INTERNAL";
    }

    /// <summary>
    /// Escalation channels.
    /// </summary>
    public static class EscalationChannels
    {
        public const string EMAIL = "EMAIL";
        public const string WEBHOOK = "WEBHOOK";
        public const string TEAMS = "TEAMS";
        public const string SMS = "SMS";
        public const string API = "API";
    }

    /// <summary>
    /// Escalation delivery statuses.
    /// </summary>
    public static class EscalationDeliveryStatuses
    {
        public const string PENDING = "PENDING";
        public const string SENT = "SENT";
        public const string DELIVERED = "DELIVERED";
        public const string FAILED = "FAILED";
        public const string RETRYING = "RETRYING";
    }
}
