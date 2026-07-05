using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities.Ops
{
    /// <summary>
    /// Entity for tracking Sentinel rule executions.
    /// Provides audit trail of all rule evaluations and actions.
    /// Per Section I of KoreNet Ops Control Plane specification.
    /// </summary>
    [Table("sentinel_rule_execution", Schema = "ops")]
    public class SentinelRuleExecutionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("rule_id")]
        public Guid RuleId { get; set; }

        [Required]
        [Column("rule_code")]
        [MaxLength(50)]
        public string RuleCode { get; set; } = string.Empty;

        [Required]
        [Column("rule_name")]
        [MaxLength(255)]
        public string RuleName { get; set; } = string.Empty;

        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [Column("correlation_id")]
        public Guid CorrelationId { get; set; }

        [Column("txn_state_id")]
        public Guid? TxnStateId { get; set; }

        [Required]
        [Column("trigger_event_id")]
        public Guid TriggerEventId { get; set; }

        [Required]
        [Column("trigger_event_type")]
        [MaxLength(100)]
        public string TriggerEventType { get; set; } = string.Empty;

        [Required]
        [Column("evaluated_at")]
        public DateTime EvaluatedAt { get; set; }

        [Required]
        [Column("condition_met")]
        public bool ConditionMet { get; set; }

        [Column("condition_evaluation_json")]
        public string? ConditionEvaluationJson { get; set; }

        [Column("action_executed")]
        public bool ActionExecuted { get; set; } = false;

        [Column("action_type")]
        [MaxLength(50)]
        public string? ActionType { get; set; }

        [Column("action_result")]
        [MaxLength(50)]
        public string? ActionResult { get; set; }

        [Column("action_output_json")]
        public string? ActionOutputJson { get; set; }

        [Column("action_error")]
        [MaxLength(2000)]
        public string? ActionError { get; set; }

        [Column("action_executed_at")]
        public DateTime? ActionExecutedAt { get; set; }

        [Column("action_duration_ms")]
        public long? ActionDurationMs { get; set; }

        [Column("suppressed")]
        public bool Suppressed { get; set; } = false;

        [Column("suppression_reason")]
        [MaxLength(500)]
        public string? SuppressionReason { get; set; }

        [Column("cooldown_active")]
        public bool CooldownActive { get; set; } = false;

        [Column("cooldown_expires_at")]
        public DateTime? CooldownExpiresAt { get; set; }

        [Column("dedupe_key")]
        [MaxLength(255)]
        public string? DedupeKey { get; set; }

        [Column("dedupe_hit")]
        public bool DedupeHit { get; set; } = false;

        [Column("created_case_id")]
        public Guid? CreatedCaseId { get; set; }

        [Column("created_freeze_id")]
        public Guid? CreatedFreezeId { get; set; }

        [Column("created_approval_id")]
        public Guid? CreatedApprovalId { get; set; }

        [Column("created_evidence_pack_id")]
        public Guid? CreatedEvidencePackId { get; set; }

        [Column("notifications_sent_json")]
        public string? NotificationsSentJson { get; set; }

        [Column("logic_app_run_id")]
        [MaxLength(255)]
        public string? LogicAppRunId { get; set; }

        [Column("execution_context_json")]
        public string? ExecutionContextJson { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [ForeignKey("RuleId")]
        public virtual SentinelRuleEntity? Rule { get; set; }

        [ForeignKey("TxnStateId")]
        public virtual TxnStateEntity? TxnState { get; set; }
    }
}
