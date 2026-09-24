using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for escalation records.
    /// Tracks all escalations in the system.
    /// Per Section B of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("escalation_record", Schema = "ops")]
    public class EscalationRecordEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("escalation_id")]
        [MaxLength(100)]
        public string EscalationId { get; set; } = string.Empty;

        [Column("kore_id")]
        [MaxLength(100)]
        public string? KoreId { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("txn_state_id")]
        public Guid? TxnStateId { get; set; }

        [Column("case_id")]
        public Guid? CaseId { get; set; }

        [Required]
        [Column("escalation_type")]
        [MaxLength(50)]
        public string EscalationType { get; set; } = string.Empty;

        [Required]
        [Column("escalation_reason")]
        [MaxLength(2000)]
        public string EscalationReason { get; set; } = string.Empty;

        [Required]
        [Column("escalation_category")]
        [MaxLength(50)]
        public string EscalationCategory { get; set; } = string.Empty;

        [Required]
        [Column("previous_level")]
        public int PreviousLevel { get; set; } = 0;

        [Required]
        [Column("new_level")]
        public int NewLevel { get; set; } = 1;

        [Required]
        [Column("escalated_at")]
        public DateTime EscalatedAt { get; set; }

        [Column("escalated_by_system")]
        [MaxLength(100)]
        public string? EscalatedBySystem { get; set; }

        [Column("escalated_by_component")]
        [MaxLength(100)]
        public string? EscalatedByComponent { get; set; }

        [Column("escalated_by_user")]
        [MaxLength(100)]
        public string? EscalatedByUser { get; set; }

        [Column("escalated_by_rule_id")]
        public Guid? EscalatedByRuleId { get; set; }

        [Column("escalated_by_rule_name")]
        [MaxLength(255)]
        public string? EscalatedByRuleName { get; set; }

        [Column("trigger_event_id")]
        public Guid? TriggerEventId { get; set; }

        [Column("trigger_event_type")]
        [MaxLength(100)]
        public string? TriggerEventType { get; set; }

        [Column("previous_assignee_user_id")]
        [MaxLength(100)]
        public string? PreviousAssigneeUserId { get; set; }

        [Column("previous_assignee_team")]
        [MaxLength(100)]
        public string? PreviousAssigneeTeam { get; set; }

        [Column("new_assignee_user_id")]
        [MaxLength(100)]
        public string? NewAssigneeUserId { get; set; }

        [Column("new_assignee_team")]
        [MaxLength(100)]
        public string? NewAssigneeTeam { get; set; }

        [Column("previous_priority")]
        [MaxLength(20)]
        public string? PreviousPriority { get; set; }

        [Column("new_priority")]
        [MaxLength(20)]
        public string? NewPriority { get; set; }

        [Column("previous_sla_deadline")]
        public DateTime? PreviousSlaDeadline { get; set; }

        [Column("new_sla_deadline")]
        public DateTime? NewSlaDeadline { get; set; }

        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        [Column("sla_breach_type")]
        [MaxLength(50)]
        public string? SlaBreachType { get; set; }

        [Column("sla_breach_duration_ms")]
        public long? SlaBreachDurationMs { get; set; }

        [Column("amount")]
        [Precision(18, 4)]
        public decimal? Amount { get; set; }

        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        [Column("bank_code")]
        [MaxLength(20)]
        public string? BankCode { get; set; }

        [Column("provider_id")]
        [MaxLength(100)]
        public string? ProviderId { get; set; }

        [Column("notifications_sent_json")]
        public string? NotificationsSentJson { get; set; }

        [Column("actions_taken_json")]
        public string? ActionsTakenJson { get; set; }

        [Column("resolved")]
        public bool Resolved { get; set; } = false;

        [Column("resolved_at")]
        public DateTime? ResolvedAt { get; set; }

        [Column("resolved_by")]
        [MaxLength(100)]
        public string? ResolvedBy { get; set; }

        [Column("resolution_summary")]
        [MaxLength(2000)]
        public string? ResolutionSummary { get; set; }

        [Column("escalation_duration_ms")]
        public long? EscalationDurationMs { get; set; }

        [Column("context_snapshot_json")]
        public string? ContextSnapshotJson { get; set; }

        [Column("metadata_json")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        [ForeignKey("TxnStateId")]
        public virtual TxnStateEntity? TxnState { get; set; }
    }

    /// <summary>
    /// Escalation types.
    /// </summary>
    public static class EscalationTypes
    {
        public const string SLA_BREACH = "SLA_BREACH";
        public const string MISMATCH = "MISMATCH";
        public const string COMPLIANCE = "COMPLIANCE";
        public const string FRAUD = "FRAUD";
        public const string MANUAL = "MANUAL";
        public const string RULE_TRIGGERED = "RULE_TRIGGERED";
        public const string TIMEOUT = "TIMEOUT";
    }

    /// <summary>
    /// Escalation categories.
    /// </summary>
    public static class EscalationCategories
    {
        public const string PROVIDER_ACK_SLA = "PROVIDER_ACK_SLA";
        public const string BANK_CREDIT_SLA = "BANK_CREDIT_SLA";
        public const string STATEMENT_SLA = "STATEMENT_SLA";
        public const string RESOLUTION_SLA = "RESOLUTION_SLA";
        public const string AMOUNT_MISMATCH = "AMOUNT_MISMATCH";
        public const string MISSING_CREDIT = "MISSING_CREDIT";
        public const string MISSING_INTERNAL = "MISSING_INTERNAL";
        public const string BENEFICIARY_CHANGE = "BENEFICIARY_CHANGE";
        public const string HIGH_VALUE = "HIGH_VALUE";
        public const string COMPLEXITY = "COMPLEXITY";
        public const string CUSTOMER_REQUEST = "CUSTOMER_REQUEST";
    }
}
