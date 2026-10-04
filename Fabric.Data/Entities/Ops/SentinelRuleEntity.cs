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
        [Column("Id")]
        public Guid Id { get; set; }

        [Required]
        [Column("RuleCode")]
        [MaxLength(100)]
        public string RuleCode { get; set; } = string.Empty;

        [Required]
        [Column("RuleName")]
        [MaxLength(200)]
        public string RuleName { get; set; } = string.Empty;

        [Column("Description")]
        [MaxLength(2000)]
        public string? RuleDescription { get; set; }

        [Required]
        [Column("RuleCategory")]
        [MaxLength(50)]
        public string RuleCategory { get; set; } = string.Empty;

        [Required]
        [Column("RuleType")]
        [MaxLength(50)]
        public string RuleType { get; set; } = string.Empty;

        [Required]
        [Column("TriggerEventTypesJson")]
        public string TriggerEventTypesJson { get; set; } = "[]";

        [Required]
        [Column("ConditionExpression")]
        public string ConditionExpression { get; set; } = string.Empty;

        [Column("ConditionParametersJson")]
        public string? ConditionParametersJson { get; set; }

        [Required]
        [Column("ActionType")]
        [MaxLength(50)]
        public string ActionType { get; set; } = string.Empty;

        [Column("ActionParametersJson")]
        public string? ActionParametersJson { get; set; }

        [Column("TargetState")]
        [MaxLength(50)]
        public string? TargetState { get; set; }

        [Required]
        [Column("Priority")]
        public int Priority { get; set; } = 100;

        [Column("Severity")]
        [MaxLength(20)]
        public string? Severity { get; set; }

        [Column("BankCodesJson")]
        public string? BankCodesJson { get; set; }

        [Column("ProviderIdsJson")]
        public string? ProviderIdsJson { get; set; }

        [Column("MinAmount")]
        [Precision(18, 4)]
        public decimal? MinAmount { get; set; }

        [Column("MaxAmount")]
        [Precision(18, 4)]
        public decimal? MaxAmount { get; set; }

        [Column("CurrenciesJson")]
        public string? CurrenciesJson { get; set; }

        [Column("CooldownSeconds")]
        public int? CooldownSeconds { get; set; }

        [Column("MaxExecutionsPerHour")]
        public int? MaxExecutionsPerHour { get; set; }

        [Column("DedupeWindowSeconds")]
        public int? DedupeWindowSeconds { get; set; }

        [Column("RequiresApproval")]
        public bool RequiresApproval { get; set; } = false;

        [Column("ApprovalRolesJson")]
        public string? ApprovalRolesJson { get; set; }

        [Column("NotificationChannelsJson")]
        public string? NotificationChannelsJson { get; set; }

        [Column("NotificationTemplate")]
        [MaxLength(500)]
        public string? NotificationTemplate { get; set; }

        [Required]
        [Column("IsEnabled")]
        public bool IsEnabled { get; set; } = true;

        [Column("EnabledAt")]
        public DateTime? EnabledAt { get; set; }

        [Column("DisabledAt")]
        public DateTime? DisabledAt { get; set; }

        [Column("DisabledReason")]
        [MaxLength(500)]
        public string? DisabledReason { get; set; }

        [Column("EffectiveFrom")]
        public DateTime? EffectiveFrom { get; set; }

        [Column("EffectiveUntil")]
        public DateTime? EffectiveUntil { get; set; }

        [Column("ExecutionCount")]
        public long ExecutionCount { get; set; } = 0;

        [Column("LastExecutedAt")]
        public DateTime? LastExecutedAt { get; set; }

        [Column("LastExecutionResult")]
        [MaxLength(50)]
        public string? LastExecutionResult { get; set; }

        [Column("MetadataJson")]
        public string? MetadataJson { get; set; }

        [Required]
        [Column("CreatedAt")]
        public DateTime CreatedAt { get; set; }

        [Column("CreatedBy")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [Column("UpdatedAt")]
        public DateTime? UpdatedAt { get; set; }

        [Column("UpdatedBy")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        [Column("RowVersion")]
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
