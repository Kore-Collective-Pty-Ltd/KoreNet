using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for Sentinel rules.
    /// Stores configurable rules for Sentinel to evaluate.
    /// Per Section I of KoreNet Ops Control Plane specification.
    /// Rules are editable without redeploy.
    /// </summary>
    [Table("sentinel_rule", Schema = "ops")]
    public class SentinelRuleEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("rule_code")]
        [MaxLength(50)]
        public string RuleCode { get; set; } = string.Empty;

        [Required]
        [Column("rule_name")]
        [MaxLength(255)]
        public string RuleName { get; set; } = string.Empty;

        [Column("rule_description")]
        [MaxLength(2000)]
        public string? RuleDescription { get; set; }

        [Required]
        [Column("rule_category")]
        [MaxLength(50)]
        public string RuleCategory { get; set; } = string.Empty;

        [Required]
        [Column("rule_type")]
        [MaxLength(50)]
        public string RuleType { get; set; } = string.Empty;

        [Required]
        [Column("trigger_event_types_json")]
        public string TriggerEventTypesJson { get; set; } = "[]";

        [Required]
        [Column("condition_expression")]
        public string ConditionExpression { get; set; } = string.Empty;

        [Column("condition_parameters_json")]
        public string? ConditionParametersJson { get; set; }

        [Required]
        [Column("action_type")]
        [MaxLength(50)]
        public string ActionType { get; set; } = string.Empty;

        [Column("action_parameters_json")]
        public string? ActionParametersJson { get; set; }

        [Column("target_state")]
        [MaxLength(50)]
        public string? TargetState { get; set; }

        [Required]
        [Column("priority")]
        public int Priority { get; set; } = 100;

        [Column("severity")]
        [MaxLength(20)]
        public string? Severity { get; set; }

        [Column("bank_codes_json")]
        public string? BankCodesJson { get; set; }

        [Column("provider_ids_json")]
        public string? ProviderIdsJson { get; set; }

        [Column("min_amount")]
        [Precision(18, 4)]
        public decimal? MinAmount { get; set; }

        [Column("max_amount")]
        [Precision(18, 4)]
        public decimal? MaxAmount { get; set; }

        [Column("currencies_json")]
        public string? CurrenciesJson { get; set; }

        [Column("cooldown_seconds")]
        public int? CooldownSeconds { get; set; }

        [Column("max_executions_per_hour")]
        public int? MaxExecutionsPerHour { get; set; }

        [Column("dedupe_window_seconds")]
        public int? DedupeWindowSeconds { get; set; }

        [Column("requires_approval")]
        public bool RequiresApproval { get; set; } = false;

        [Column("approval_roles_json")]
        public string? ApprovalRolesJson { get; set; }

        [Column("notification_channels_json")]
        public string? NotificationChannelsJson { get; set; }

        [Column("notification_template")]
        [MaxLength(500)]
        public string? NotificationTemplate { get; set; }

        [Required]
        [Column("is_enabled")]
        public bool IsEnabled { get; set; } = true;

        [Column("enabled_at")]
        public DateTime? EnabledAt { get; set; }

        [Column("disabled_at")]
        public DateTime? DisabledAt { get; set; }

        [Column("disabled_reason")]
        [MaxLength(500)]
        public string? DisabledReason { get; set; }

        [Column("effective_from")]
        public DateTime? EffectiveFrom { get; set; }

        [Column("effective_until")]
        public DateTime? EffectiveUntil { get; set; }

        [Column("execution_count")]
        public long ExecutionCount { get; set; } = 0;

        [Column("last_executed_at")]
        public DateTime? LastExecutedAt { get; set; }

        [Column("last_execution_result")]
        [MaxLength(50)]
        public string? LastExecutionResult { get; set; }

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

    /// <summary>
    /// Sentinel rule categories.
    /// </summary>
    public static class SentinelRuleCategories
    {
        public const string SLA_BREACH = "SLA_BREACH";
        public const string RECONCILIATION = "RECONCILIATION";
        public const string COMPLIANCE = "COMPLIANCE";
        public const string FRAUD = "FRAUD";
        public const string OPERATIONAL = "OPERATIONAL";
        public const string NOTIFICATION = "NOTIFICATION";
    }

    /// <summary>
    /// Sentinel rule types.
    /// </summary>
    public static class SentinelRuleTypes
    {
        public const string SLA_BREACH = "SLA_BREACH";
        public const string BANK_CREDIT_NO_INTERNAL = "BANK_CREDIT_NO_INTERNAL";
        public const string INTERNAL_NO_BANK_SIGNAL = "INTERNAL_NO_BANK_SIGNAL";
        public const string BENEFICIARY_CHANGE = "BENEFICIARY_CHANGE";
        public const string NOISE_SUPPRESSION = "NOISE_SUPPRESSION";
        public const string AMOUNT_THRESHOLD = "AMOUNT_THRESHOLD";
        public const string PATTERN_MATCH = "PATTERN_MATCH";
    }

    /// <summary>
    /// Sentinel rule action types.
    /// </summary>
    public static class SentinelRuleActionTypes
    {
        public const string ESCALATE = "ESCALATE";
        public const string FREEZE_REQUEST = "FREEZE_REQUEST";
        public const string CREATE_CASE = "CREATE_CASE";
        public const string NOTIFY = "NOTIFY";
        public const string REQUEST_EVIDENCE = "REQUEST_EVIDENCE";
        public const string REQUEST_APPROVAL = "REQUEST_APPROVAL";
        public const string TRIGGER_LOGIC_APP = "TRIGGER_LOGIC_APP";
        public const string SUPPRESS = "SUPPRESS";
    }
}
