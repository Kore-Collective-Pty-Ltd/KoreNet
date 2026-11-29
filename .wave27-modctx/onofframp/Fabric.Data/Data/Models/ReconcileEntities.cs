using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Data.Models;

/// <summary>
/// EF Core persistence entities for the KoreReconcile module — migrated from
/// KoreReconcile.Data's private PostgreSQL schema into the shared Fabric store.
/// All tables stay in the 'reconcile' schema with snake_case columns; content is
/// verbatim from the original entity classes (attributes included).
/// </summary>
// ── Migrated from CorridorConfigurationEntity.cs ──

/// <summary>
/// Entity for storing corridor-specific SLA and configuration settings.
/// </summary>
[Table("reconcile_corridor_configuration", Schema = "reconcile")]
[Index(nameof(CorridorCode), IsUnique = true)]
[Index(nameof(SenderBankCode))]
[Index(nameof(BeneficiaryBankCode))]
[Index(nameof(IsActive))]
public class CorridorConfigurationEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required]
    [Column("corridor_code")]
    [MaxLength(50)]
    public string CorridorCode { get; set; } = string.Empty;

    [Required]
    [Column("corridor_name")]
    [MaxLength(255)]
    public string CorridorName { get; set; } = string.Empty;

    [Column("description")]
    [MaxLength(1000)]
    public string? Description { get; set; }

    [Column("sender_bank_code")]
    [MaxLength(20)]
    public string? SenderBankCode { get; set; }

    [Column("sender_bank_name")]
    [MaxLength(255)]
    public string? SenderBankName { get; set; }

    [Column("correspondent_bank_code")]
    [MaxLength(20)]
    public string? CorrespondentBankCode { get; set; }

    [Column("correspondent_bank_name")]
    [MaxLength(255)]
    public string? CorrespondentBankName { get; set; }

    [Column("beneficiary_bank_code")]
    [MaxLength(20)]
    public string? BeneficiaryBankCode { get; set; }

    [Column("beneficiary_bank_name")]
    [MaxLength(255)]
    public string? BeneficiaryBankName { get; set; }

    [Column("currency")]
    [MaxLength(3)]
    public string? Currency { get; set; }

    [Column("country_code")]
    [MaxLength(2)]
    public string? CountryCode { get; set; }

    [Column("region")]
    [MaxLength(50)]
    public string? Region { get; set; }

    [Required]
    [Column("sla_ack_to_debit_minutes")]
    public int SlaAckToDebitMinutes { get; set; } = 120;

    [Required]
    [Column("sla_debit_to_inbound_minutes")]
    public int SlaDebitToInboundMinutes { get; set; } = 360;

    [Required]
    [Column("sla_inbound_to_credit_minutes")]
    public int SlaInboundToCreditMinutes { get; set; } = 120;

    [Required]
    [Column("sla_total_max_minutes")]
    public int SlaTotalMaxMinutes { get; set; } = 1440;

    [Required]
    [Column("sla_high_severity_escalation_minutes")]
    public int SlaHighSeverityEscalationMinutes { get; set; } = 1440;

    [Column("use_business_hours")]
    public bool UseBusinessHours { get; set; } = false;

    [Column("business_hours_start")]
    public TimeOnly? BusinessHoursStart { get; set; }

    [Column("business_hours_end")]
    public TimeOnly? BusinessHoursEnd { get; set; }

    [Column("business_hours_timezone")]
    [MaxLength(50)]
    public string? BusinessHoursTimezone { get; set; }

    [Column("exclude_weekends")]
    public bool ExcludeWeekends { get; set; } = false;

    [Column("holiday_dates")]
    public DateTime[]? HolidayDates { get; set; }

    [Column("poll_interval_seconds")]
    public int PollIntervalSeconds { get; set; } = 300;

    [Column("max_poll_attempts")]
    public int MaxPollAttempts { get; set; } = 100;

    [Column("retry_delay_seconds")]
    public int RetryDelaySeconds { get; set; } = 60;

    [Column("max_retry_attempts")]
    public int MaxRetryAttempts { get; set; } = 3;

    [Column("circuit_breaker_threshold")]
    public int CircuitBreakerThreshold { get; set; } = 5;

    [Column("circuit_breaker_timeout_seconds")]
    public int CircuitBreakerTimeoutSeconds { get; set; } = 300;

    [Column("message_ack_connector")]
    [MaxLength(100)]
    public string? MessageAckConnector { get; set; }

    [Column("nostro_connector")]
    [MaxLength(100)]
    public string? NostroConnector { get; set; }

    [Column("gpi_connector")]
    [MaxLength(100)]
    public string? GpiConnector { get; set; }

    [Column("inbound_visibility_connector")]
    [MaxLength(100)]
    public string? InboundVisibilityConnector { get; set; }

    [Column("escalation_email")]
    [MaxLength(255)]
    public string? EscalationEmail { get; set; }

    [Column("escalation_webhook_url")]
    [MaxLength(500)]
    public string? EscalationWebhookUrl { get; set; }

    [Column("escalation_teams_channel")]
    [MaxLength(255)]
    public string? EscalationTeamsChannel { get; set; }

    [Column("auto_escalate")]
    public bool AutoEscalate { get; set; } = true;

    [Column("auto_close_on_settlement")]
    public bool AutoCloseOnSettlement { get; set; } = true;

    [Column("require_manual_ack")]
    public bool RequireManualAck { get; set; } = false;

    [Column("duplicate_detection_enabled")]
    public bool DuplicateDetectionEnabled { get; set; } = true;

    [Column("duplicate_guard_expiry_hours")]
    public int DuplicateGuardExpiryHours { get; set; } = 168;

    [Required]
    [Column("is_active")]
    public bool IsActive { get; set; } = true;

    [Column("priority")]
    public int Priority { get; set; } = 100;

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

    [Column("row_version")]
    [Timestamp]
    public byte[]? RowVersion { get; set; }
}
// ── Migrated from DuplicateGuardEntity.cs ──

/// <summary>
/// Entity for tracking duplicate detection and idempotency locks.
/// Idempotency key: SHA256 hash of (UETR | Amount | Currency | ValueDate | BeneficiaryKey)
/// </summary>
[Table("reconcile_duplicate_guard", Schema = "reconcile")]
[Index(nameof(IdempotencyKey), IsUnique = true)]
[Index(nameof(Uetr))]
[Index(nameof(Status))]
[Index(nameof(CreatedAt))]
[Index(nameof(ExpiresAt))]
public class DuplicateGuardEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required]
    [Column("idempotency_key")]
    [MaxLength(64)]
    public string IdempotencyKey { get; set; } = string.Empty;

    [Required]
    [Column("uetr")]
    [MaxLength(36)]
    public string Uetr { get; set; } = string.Empty;

    [Required]
    [Column("amount")]
    [Precision(18, 4)]
    public decimal Amount { get; set; }

    [Required]
    [Column("currency")]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    [Required]
    [Column("value_date")]
    public DateTime ValueDate { get; set; }

    [Required]
    [Column("beneficiary_key")]
    [MaxLength(255)]
    public string BeneficiaryKey { get; set; } = string.Empty;

    [Column("sender_bank_code")]
    [MaxLength(20)]
    public string? SenderBankCode { get; set; }

    [Column("beneficiary_bank_code")]
    [MaxLength(20)]
    public string? BeneficiaryBankCode { get; set; }

    [Required]
    [Column("transaction_id")]
    public long TransactionId { get; set; }

    [Required]
    [Column("status")]
    [MaxLength(30)]
    public string Status { get; set; } = "ACTIVE";

    [Column("duplicate_count")]
    public int DuplicateCount { get; set; } = 0;

    [Column("last_duplicate_at")]
    public DateTime? LastDuplicateAt { get; set; }

    [Column("last_duplicate_uetr")]
    [MaxLength(36)]
    public string? LastDuplicateUetr { get; set; }

    [Column("duplicate_uetrs")]
    public string[]? DuplicateUetrs { get; set; }

    [Column("is_replacement")]
    public bool IsReplacement { get; set; } = false;

    [Column("replacement_reason")]
    [MaxLength(500)]
    public string? ReplacementReason { get; set; }

    [Column("prior_uetr_reference")]
    [MaxLength(36)]
    public string? PriorUetrReference { get; set; }

    [Column("prior_transaction_id")]
    public long? PriorTransactionId { get; set; }

    [Column("lock_acquired_at")]
    public DateTime? LockAcquiredAt { get; set; }

    [Column("lock_released_at")]
    public DateTime? LockReleasedAt { get; set; }

    [Column("lock_holder")]
    [MaxLength(100)]
    public string? LockHolder { get; set; }

    [Required]
    [Column("expires_at")]
    public DateTime ExpiresAt { get; set; }

    [Column("metadata_json")]
    public string? MetadataJson { get; set; }

    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    [Column("updated_at")]
    public DateTime? UpdatedAt { get; set; }

    [ForeignKey(nameof(TransactionId))]
    public virtual ReconcileTransactionEntity? Transaction { get; set; }

    [ForeignKey(nameof(PriorTransactionId))]
    public virtual ReconcileTransactionEntity? PriorTransaction { get; set; }
}

/// <summary>
/// Duplicate guard status values.
/// </summary>
public static class DuplicateGuardStatuses
{
    public const string ACTIVE = "ACTIVE";
    public const string DUPLICATE_DETECTED = "DUPLICATE_DETECTED";
    public const string DUPLICATE_CONFIRMED = "DUPLICATE_CONFIRMED";
    public const string REPLACEMENT_ALLOWED = "REPLACEMENT_ALLOWED";
    public const string EXPIRED = "EXPIRED";
    public const string RELEASED = "RELEASED";
}
// ── Migrated from ReconcileEvidenceEntity.cs ──

/// <summary>
/// Entity for storing evidence records that support state transitions.
/// Every transition must store evidence with source type, bank, payload, and timestamp.
/// </summary>
[Table("reconcile_evidence", Schema = "reconcile")]
[Index(nameof(TransactionId))]
[Index(nameof(LegId))]
[Index(nameof(EvidenceType))]
[Index(nameof(SourceBank))]
[Index(nameof(ObservedAt))]
[Index(nameof(TransactionId), nameof(EvidenceType))]
public class ReconcileEvidenceEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required]
    [Column("transaction_id")]
    public long TransactionId { get; set; }

    [Column("leg_id")]
    public long? LegId { get; set; }

    [Required]
    [Column("evidence_type")]
    [MaxLength(50)]
    public string EvidenceType { get; set; } = string.Empty;

    [Required]
    [Column("source_type")]
    [MaxLength(50)]
    public string SourceType { get; set; } = string.Empty;

    [Required]
    [Column("source_bank")]
    [MaxLength(20)]
    public string SourceBank { get; set; } = string.Empty;

    [Column("source_bank_name")]
    [MaxLength(255)]
    public string? SourceBankName { get; set; }

    [Column("external_ref")]
    [MaxLength(100)]
    public string? ExternalRef { get; set; }

    [Column("payload_redacted_json")]
    public string? PayloadRedactedJson { get; set; }

    [Column("payload_hash")]
    [MaxLength(64)]
    public string? PayloadHash { get; set; }

    [Column("payload_encrypted")]
    public bool PayloadEncrypted { get; set; } = false;

    [Column("parsed_uetr")]
    [MaxLength(36)]
    public string? ParsedUetr { get; set; }

    [Column("parsed_amount")]
    [Precision(18, 4)]
    public decimal? ParsedAmount { get; set; }

    [Column("parsed_currency")]
    [MaxLength(3)]
    public string? ParsedCurrency { get; set; }

    [Column("parsed_value_date")]
    public DateTime? ParsedValueDate { get; set; }

    [Column("parsed_status")]
    [MaxLength(50)]
    public string? ParsedStatus { get; set; }

    [Column("parsed_reference")]
    [MaxLength(100)]
    public string? ParsedReference { get; set; }

    [Column("parsed_fields_json")]
    public string? ParsedFieldsJson { get; set; }

    [Column("triggered_event")]
    [MaxLength(50)]
    public string? TriggeredEvent { get; set; }

    [Column("triggered_state_change")]
    [MaxLength(50)]
    public string? TriggeredStateChange { get; set; }

    [Column("validation_result")]
    [MaxLength(50)]
    public string? ValidationResult { get; set; }

    [Column("validation_errors")]
    public string[]? ValidationErrors { get; set; }

    [Required]
    [Column("observed_at")]
    public DateTime ObservedAt { get; set; }

    [Column("processed_at")]
    public DateTime? ProcessedAt { get; set; }

    [Column("connector_name")]
    [MaxLength(100)]
    public string? ConnectorName { get; set; }

    [Column("poll_run_id")]
    public long? PollRunId { get; set; }

    [Column("metadata_json")]
    public string? MetadataJson { get; set; }

    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    [Column("created_by")]
    [MaxLength(100)]
    public string? CreatedBy { get; set; }

    [ForeignKey(nameof(TransactionId))]
    public virtual ReconcileTransactionEntity? Transaction { get; set; }

    [ForeignKey(nameof(LegId))]
    public virtual ReconcileLegEntity? Leg { get; set; }

    [ForeignKey(nameof(PollRunId))]
    public virtual ReconcilePollRunEntity? PollRun { get; set; }
}

/// <summary>
/// Evidence types for reconciliation.
/// </summary>
public static class EvidenceTypes
{
    public const string ACK = "ACK";
    public const string MT900 = "MT900";
    public const string MT910 = "MT910";
    public const string MT940 = "MT940";
    public const string MT950 = "MT950";
    public const string GPI_STATUS = "GPI_STATUS";
    public const string NOSTRO_LEDGER = "NOSTRO_LEDGER";
    public const string NOSTRO_DEBIT = "NOSTRO_DEBIT";
    public const string NOSTRO_CREDIT = "NOSTRO_CREDIT";
    public const string INBOUND_REF = "INBOUND_REF";
    public const string CREDIT_REF = "CREDIT_REF";
    public const string CORRESPONDENT_STATUS = "CORRESPONDENT_STATUS";
    public const string BENEFICIARY_STATUS = "BENEFICIARY_STATUS";
    public const string MANUAL_ENTRY = "MANUAL_ENTRY";
    public const string OPERATOR_OVERRIDE = "OPERATOR_OVERRIDE";
    public const string SYSTEM_TIMEOUT = "SYSTEM_TIMEOUT";
    public const string DUPLICATE_DETECTION = "DUPLICATE_DETECTION";
    public const string UETR_MISMATCH = "UETR_MISMATCH";
}

/// <summary>
/// Source types for evidence.
/// </summary>
public static class SourceTypes
{
    public const string SENDER = "SENDER";
    public const string CORRESPONDENT = "CORRESPONDENT";
    public const string BENEFICIARY = "BENEFICIARY";
    public const string GPI_TRACKER = "GPI_TRACKER";
    public const string NOSTRO_SYSTEM = "NOSTRO_SYSTEM";
    public const string SWIFT_NETWORK = "SWIFT_NETWORK";
    public const string INTERNAL_SYSTEM = "INTERNAL_SYSTEM";
    public const string OPERATOR = "OPERATOR";
}
// ── Migrated from ReconcileIncidentEntity.cs ──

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
// ── Migrated from ReconcileIncidentHistoryEntity.cs ──

/// <summary>
/// Entity for tracking incident history and audit trail.
/// </summary>
[Table("reconcile_incident_history", Schema = "reconcile")]
[Index(nameof(IncidentId))]
[Index(nameof(ActionType))]
[Index(nameof(CreatedAt))]
public class ReconcileIncidentHistoryEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("action_type")]
    [MaxLength(50)]
    public string ActionType { get; set; } = string.Empty;

    [Column("previous_status")]
    [MaxLength(30)]
    public string? PreviousStatus { get; set; }

    [Column("new_status")]
    [MaxLength(30)]
    public string? NewStatus { get; set; }

    [Column("previous_severity")]
    [MaxLength(20)]
    public string? PreviousSeverity { get; set; }

    [Column("new_severity")]
    [MaxLength(20)]
    public string? NewSeverity { get; set; }

    [Column("action_detail")]
    [MaxLength(2000)]
    public string? ActionDetail { get; set; }

    [Column("notes")]
    [MaxLength(4000)]
    public string? Notes { get; set; }

    [Column("performed_by")]
    [MaxLength(100)]
    public string? PerformedBy { get; set; }

    [Column("performed_by_role")]
    [MaxLength(50)]
    public string? PerformedByRole { get; set; }

    [Column("correlation_id")]
    public Guid? CorrelationId { get; set; }

    [Column("metadata_json")]
    public string? MetadataJson { get; set; }

    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public virtual ReconcileIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Incident history action types.
/// </summary>
public static class IncidentHistoryActionTypes
{
    public const string CREATED = "CREATED";
    public const string STATUS_CHANGED = "STATUS_CHANGED";
    public const string SEVERITY_CHANGED = "SEVERITY_CHANGED";
    public const string ACKNOWLEDGED = "ACKNOWLEDGED";
    public const string ESCALATION_SENT = "ESCALATION_SENT";
    public const string ESCALATION_FAILED = "ESCALATION_FAILED";
    public const string ESCALATION_RETRIED = "ESCALATION_RETRIED";
    public const string NOTE_ADDED = "NOTE_ADDED";
    public const string AUTOMATION_PAUSED = "AUTOMATION_PAUSED";
    public const string AUTOMATION_RESUMED = "AUTOMATION_RESUMED";
    public const string RESOLUTION_STARTED = "RESOLUTION_STARTED";
    public const string RESOLUTION_COMPLETED = "RESOLUTION_COMPLETED";
    public const string CLOSED = "CLOSED";
    public const string REOPENED = "REOPENED";
    public const string MERGED = "MERGED";
    public const string LINKED = "LINKED";
}
// ── Migrated from ReconcileLegEntity.cs ──

/// <summary>
/// Entity for tracking individual bank legs (sender, correspondent, beneficiary) in a reconciliation transaction.
/// </summary>
[Table("reconcile_leg", Schema = "reconcile")]
[Index(nameof(TransactionId))]
[Index(nameof(LegType))]
[Index(nameof(BankCode))]
[Index(nameof(Status))]
[Index(nameof(ExternalRef))]
[Index(nameof(TransactionId), nameof(LegType), IsUnique = true)]
public class ReconcileLegEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required]
    [Column("transaction_id")]
    public long TransactionId { get; set; }

    [Required]
    [Column("leg_type")]
    [MaxLength(20)]
    public string LegType { get; set; } = string.Empty;

    [Required]
    [Column("bank_code")]
    [MaxLength(20)]
    public string BankCode { get; set; } = string.Empty;

    [Column("bank_name")]
    [MaxLength(255)]
    public string? BankName { get; set; }

    [Required]
    [Column("status")]
    [MaxLength(30)]
    public string Status { get; set; } = "PENDING";

    [Column("previous_status")]
    [MaxLength(30)]
    public string? PreviousStatus { get; set; }

    [Column("status_entered_at")]
    public DateTime? StatusEnteredAt { get; set; }

    [Column("external_ref")]
    [MaxLength(100)]
    public string? ExternalRef { get; set; }

    [Column("nostro_ref")]
    [MaxLength(100)]
    public string? NostroRef { get; set; }

    [Column("mt900_ref")]
    [MaxLength(100)]
    public string? Mt900Ref { get; set; }

    [Column("gpi_status")]
    [MaxLength(50)]
    public string? GpiStatus { get; set; }

    [Column("gpi_uetr")]
    [MaxLength(36)]
    public string? GpiUetr { get; set; }

    [Column("gpi_last_update")]
    public DateTime? GpiLastUpdate { get; set; }

    [Column("observed_uetr")]
    [MaxLength(36)]
    public string? ObservedUetr { get; set; }

    [Column("uetr_mismatch")]
    public bool UetrMismatch { get; set; } = false;

    [Column("uetr_truncated")]
    public bool UetrTruncated { get; set; } = false;

    [Column("amount")]
    [Precision(18, 4)]
    public decimal? Amount { get; set; }

    [Column("currency")]
    [MaxLength(3)]
    public string? Currency { get; set; }

    [Column("debit_confirmed")]
    public bool DebitConfirmed { get; set; } = false;

    [Column("debit_confirmed_at")]
    public DateTime? DebitConfirmedAt { get; set; }

    [Column("credit_confirmed")]
    public bool CreditConfirmed { get; set; } = false;

    [Column("credit_confirmed_at")]
    public DateTime? CreditConfirmedAt { get; set; }

    [Column("inbound_visible")]
    public bool InboundVisible { get; set; } = false;

    [Column("inbound_visible_at")]
    public DateTime? InboundVisibleAt { get; set; }

    [Column("hold_reason")]
    [MaxLength(500)]
    public string? HoldReason { get; set; }

    [Column("hold_started_at")]
    public DateTime? HoldStartedAt { get; set; }

    [Column("hold_released_at")]
    public DateTime? HoldReleasedAt { get; set; }

    [Column("last_seen_at")]
    public DateTime? LastSeenAt { get; set; }

    [Column("last_poll_at")]
    public DateTime? LastPollAt { get; set; }

    [Column("poll_count")]
    public int PollCount { get; set; } = 0;

    [Column("error_count")]
    public int ErrorCount { get; set; } = 0;

    [Column("last_error")]
    [MaxLength(1000)]
    public string? LastError { get; set; }

    [Column("last_error_at")]
    public DateTime? LastErrorAt { get; set; }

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

    [ForeignKey(nameof(TransactionId))]
    public virtual ReconcileTransactionEntity? Transaction { get; set; }

    public virtual ICollection<ReconcileEvidenceEntity> Evidence { get; set; } = new List<ReconcileEvidenceEntity>();
}
// ── Migrated from ReconcilePollRunEntity.cs ──

/// <summary>
/// Entity for tracking poll runs and their outcomes.
/// Each poll run queries bank connectors for status updates.
/// </summary>
[Table("reconcile_poll_run", Schema = "reconcile")]
[Index(nameof(TransactionId))]
[Index(nameof(StartedAt))]
[Index(nameof(Outcome))]
[Index(nameof(ConnectorName))]
[Index(nameof(TransactionId), nameof(StartedAt))]
public class ReconcilePollRunEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required]
    [Column("transaction_id")]
    public long TransactionId { get; set; }

    [Column("leg_id")]
    public long? LegId { get; set; }

    [Required]
    [Column("poll_type")]
    [MaxLength(50)]
    public string PollType { get; set; } = string.Empty;

    [Required]
    [Column("connector_name")]
    [MaxLength(100)]
    public string ConnectorName { get; set; } = string.Empty;

    [Column("connector_endpoint")]
    [MaxLength(500)]
    public string? ConnectorEndpoint { get; set; }

    [Required]
    [Column("started_at")]
    public DateTime StartedAt { get; set; }

    [Column("finished_at")]
    public DateTime? FinishedAt { get; set; }

    [Column("duration_ms")]
    public int? DurationMs { get; set; }

    [Required]
    [Column("outcome")]
    [MaxLength(30)]
    public string Outcome { get; set; } = "PENDING";

    [Column("outcome_detail")]
    [MaxLength(500)]
    public string? OutcomeDetail { get; set; }

    [Column("http_status_code")]
    public int? HttpStatusCode { get; set; }

    [Column("response_size_bytes")]
    public int? ResponseSizeBytes { get; set; }

    [Column("evidence_count")]
    public int EvidenceCount { get; set; } = 0;

    [Column("state_changed")]
    public bool StateChanged { get; set; } = false;

    [Column("previous_state")]
    [MaxLength(50)]
    public string? PreviousState { get; set; }

    [Column("new_state")]
    [MaxLength(50)]
    public string? NewState { get; set; }

    [Column("event_triggered")]
    [MaxLength(50)]
    public string? EventTriggered { get; set; }

    [Column("error")]
    [MaxLength(2000)]
    public string? Error { get; set; }

    [Column("error_code")]
    [MaxLength(50)]
    public string? ErrorCode { get; set; }

    [Column("retry_count")]
    public int RetryCount { get; set; } = 0;

    [Column("retry_scheduled_at")]
    public DateTime? RetryScheduledAt { get; set; }

    [Column("correlation_id")]
    public Guid? CorrelationId { get; set; }

    [Column("request_id")]
    [MaxLength(100)]
    public string? RequestId { get; set; }

    [Column("metadata_json")]
    public string? MetadataJson { get; set; }

    [Required]
    [Column("created_at")]
    public DateTime CreatedAt { get; set; }

    [ForeignKey(nameof(TransactionId))]
    public virtual ReconcileTransactionEntity? Transaction { get; set; }

    [ForeignKey(nameof(LegId))]
    public virtual ReconcileLegEntity? Leg { get; set; }

    public virtual ICollection<ReconcileEvidenceEntity> Evidence { get; set; } = new List<ReconcileEvidenceEntity>();
}

/// <summary>
/// Poll types for reconciliation.
/// </summary>
public static class PollTypes
{
    public const string MESSAGE_ACK = "MESSAGE_ACK";
    public const string NOSTRO_STATUS = "NOSTRO_STATUS";
    public const string GPI_STATUS = "GPI_STATUS";
    public const string INBOUND_VISIBILITY = "INBOUND_VISIBILITY";
    public const string CREDIT_STATUS = "CREDIT_STATUS";
    public const string CORRESPONDENT_STATUS = "CORRESPONDENT_STATUS";
    public const string FULL_RECONCILE = "FULL_RECONCILE";
    public const string MANUAL_POLL = "MANUAL_POLL";
}

/// <summary>
/// Poll outcomes for reconciliation.
/// </summary>
public static class PollOutcomes
{
    public const string PENDING = "PENDING";
    public const string SUCCESS = "SUCCESS";
    public const string SUCCESS_NO_CHANGE = "SUCCESS_NO_CHANGE";
    public const string SUCCESS_STATE_CHANGED = "SUCCESS_STATE_CHANGED";
    public const string SUCCESS_EVIDENCE_ADDED = "SUCCESS_EVIDENCE_ADDED";
    public const string FAILED = "FAILED";
    public const string FAILED_TIMEOUT = "FAILED_TIMEOUT";
    public const string FAILED_CONNECTION = "FAILED_CONNECTION";
    public const string FAILED_AUTH = "FAILED_AUTH";
    public const string FAILED_PARSE = "FAILED_PARSE";
    public const string FAILED_VALIDATION = "FAILED_VALIDATION";
    public const string SKIPPED = "SKIPPED";
    public const string SKIPPED_CIRCUIT_OPEN = "SKIPPED_CIRCUIT_OPEN";
    public const string CANCELLED = "CANCELLED";
}
// ── Migrated from ReconcileTransactionEntity.cs ──

/// <summary>
/// Entity for tracking reconciliation transactions with canonical UETR and internal correlation.
/// </summary>
[Table("reconcile_transaction", Schema = "reconcile")]
[Index(nameof(Uetr), IsUnique = true)]
[Index(nameof(IdempotencyKey), IsUnique = true)]
[Index(nameof(State))]
[Index(nameof(SenderBankCode))]
[Index(nameof(BeneficiaryBankCode))]
[Index(nameof(ValueDate))]
[Index(nameof(CreatedAt))]
[Index(nameof(State), nameof(CreatedAt))]
public class ReconcileTransactionEntity
{
    [Key]
    [Column("id")]
    [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
    public long Id { get; set; }

    [Required]
    [Column("uetr")]
    [MaxLength(36)]
    public string Uetr { get; set; } = string.Empty;

    [Required]
    [Column("idempotency_key")]
    [MaxLength(64)]
    public string IdempotencyKey { get; set; } = string.Empty;

    [Required]
    [Column("kore_id")]
    [MaxLength(100)]
    public string KoreId { get; set; } = string.Empty;

    [Required]
    [Column("correlation_id")]
    public Guid CorrelationId { get; set; }

    [Required]
    [Column("amount")]
    [Precision(18, 4)]
    public decimal Amount { get; set; }

    [Required]
    [Column("currency")]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    [Required]
    [Column("value_date")]
    public DateTime ValueDate { get; set; }

    [Required]
    [Column("sender_bank_code")]
    [MaxLength(20)]
    public string SenderBankCode { get; set; } = string.Empty;

    [Column("sender_bank_name")]
    [MaxLength(255)]
    public string? SenderBankName { get; set; }

    [Column("correspondent_bank_code")]
    [MaxLength(20)]
    public string? CorrespondentBankCode { get; set; }

    [Column("correspondent_bank_name")]
    [MaxLength(255)]
    public string? CorrespondentBankName { get; set; }

    [Required]
    [Column("beneficiary_bank_code")]
    [MaxLength(20)]
    public string BeneficiaryBankCode { get; set; } = string.Empty;

    [Column("beneficiary_bank_name")]
    [MaxLength(255)]
    public string? BeneficiaryBankName { get; set; }

    [Required]
    [Column("beneficiary_key")]
    [MaxLength(255)]
    public string BeneficiaryKey { get; set; } = string.Empty;

    [Column("beneficiary_account_number")]
    [MaxLength(50)]
    public string? BeneficiaryAccountNumber { get; set; }

    [Column("beneficiary_name")]
    [MaxLength(255)]
    public string? BeneficiaryName { get; set; }

    [Column("originator_reference")]
    [MaxLength(100)]
    public string? OriginatorReference { get; set; }

    [Column("transaction_reference")]
    [MaxLength(100)]
    public string? TransactionReference { get; set; }

    [Required]
    [Column("state")]
    [MaxLength(50)]
    public string State { get; set; } = "NEW";

    [Column("previous_state")]
    [MaxLength(50)]
    public string? PreviousState { get; set; }

    [Required]
    [Column("state_entered_at")]
    public DateTime StateEnteredAt { get; set; }

    [Column("state_exited_at")]
    public DateTime? StateExitedAt { get; set; }

    [Column("corridor_code")]
    [MaxLength(50)]
    public string? CorridorCode { get; set; }

    [Column("is_replacement")]
    public bool IsReplacement { get; set; } = false;

    [Column("replacement_reason")]
    [MaxLength(500)]
    public string? ReplacementReason { get; set; }

    [Column("prior_uetr_reference")]
    [MaxLength(36)]
    public string? PriorUetrReference { get; set; }

    [Column("observed_uetr_variants")]
    public string[]? ObservedUetrVariants { get; set; }

    [Column("sla_ack_to_debit_deadline")]
    public DateTime? SlaAckToDebitDeadline { get; set; }

    [Column("sla_debit_to_inbound_deadline")]
    public DateTime? SlaDebitToInboundDeadline { get; set; }

    [Column("sla_inbound_to_credit_deadline")]
    public DateTime? SlaInboundToCreditDeadline { get; set; }

    [Column("sla_total_max_deadline")]
    public DateTime? SlaTotalMaxDeadline { get; set; }

    [NotMapped]
    public DateTime? SlaAckDeadline => SlaAckToDebitDeadline;

    [NotMapped]
    public DateTime? SlaDebitDeadline => SlaDebitToInboundDeadline;

    [NotMapped]
    public DateTime? SlaInboundDeadline => SlaInboundToCreditDeadline;

    [NotMapped]
    public DateTime? SlaTotalDeadline => SlaTotalMaxDeadline;

    [Column("originated_by_us")]
    public bool OriginatedByUs { get; set; } = true;

    [Column("external_reference")]
    [MaxLength(100)]
    public string? ExternalReference { get; set; }

    [Column("payment_reference")]
    [MaxLength(100)]
    public string? PaymentReference { get; set; }

    [Column("sla_breached")]
    public bool SlaBreached { get; set; } = false;

    [Column("sla_breach_type")]
    [MaxLength(50)]
    public string? SlaBreachType { get; set; }

    [Column("sla_breached_at")]
    public DateTime? SlaBreachedAt { get; set; }

    [Column("transition_count")]
    public int TransitionCount { get; set; } = 0;

    [Column("last_poll_at")]
    public DateTime? LastPollAt { get; set; }

    [Column("next_poll_at")]
    public DateTime? NextPollAt { get; set; }

    [Column("poll_count")]
    public int PollCount { get; set; } = 0;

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

    [Column("row_version")]
    [Timestamp]
    public byte[]? RowVersion { get; set; }

    public virtual ICollection<ReconcileLegEntity> Legs { get; set; } = new List<ReconcileLegEntity>();
    public virtual ICollection<ReconcileEvidenceEntity> Evidence { get; set; } = new List<ReconcileEvidenceEntity>();
    public virtual ICollection<ReconcilePollRunEntity> PollRuns { get; set; } = new List<ReconcilePollRunEntity>();
    public virtual ICollection<ReconcileIncidentEntity> Incidents { get; set; } = new List<ReconcileIncidentEntity>();
}
