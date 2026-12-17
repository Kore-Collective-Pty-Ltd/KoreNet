using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.LedgerAssertion
{
    /// <summary>
    /// Sentinel Enforcement Action Entity - Tracks enforcement actions taken by Sentinel
    /// when bank posting is delayed or suppressed.
    /// 
    /// Modes: PASSIVE (monitor only), ASSERTIVE (demand posting), ENFORCEMENT (withdrawal + regulator escalation)
    /// 
    /// Version: 7.7.7
    /// </summary>
    [Table("sentinel_enforcement_action", Schema = "treasury")]
    [Index(nameof(LedgerTruthEventId))]
    [Index(nameof(KoreId))]
    [Index(nameof(EnforcementMode))]
    [Index(nameof(ActionType))]
    [Index(nameof(ActionStatus))]
    [Index(nameof(TriggeredAt))]
    [Index(nameof(BankSwift))]
    [Index(nameof(EscalationTier))]
    public class SentinelEnforcementActionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Reference to the ledger truth event</summary>
        [Column("ledger_truth_event_id")]
        public Guid? LedgerTruthEventId { get; set; }

        /// <summary>Reference to shadow ledger mapping (if applicable)</summary>
        [Column("shadow_ledger_mapping_id")]
        public Guid? ShadowLedgerMappingId { get; set; }

        /// <summary>KoreNet transaction identifier</summary>
        [Required]
        [Column("kore_id")]
        [MaxLength(100)]
        public string KoreId { get; set; } = string.Empty;

        /// <summary>Universal End-to-End Transaction Reference</summary>
        [Column("uetr")]
        public Guid? Uetr { get; set; }

        /// <summary>Bank SWIFT/BIC code</summary>
        [Required]
        [Column("bank_swift")]
        [MaxLength(11)]
        public string BankSwift { get; set; } = string.Empty;

        /// <summary>Bank name</summary>
        [Column("bank_name")]
        [MaxLength(255)]
        public string? BankName { get; set; }

        /// <summary>Enforcement mode: PASSIVE, ASSERTIVE, ENFORCEMENT</summary>
        [Required]
        [Column("enforcement_mode")]
        [MaxLength(20)]
        public string EnforcementMode { get; set; } = "PASSIVE";

        /// <summary>Action type: POSTING_DEMAND, TREASURY_ESCALATION, WITHDRAWAL_PREP, FORENSIC_PACK, REGULATOR_BRIEF</summary>
        [Required]
        [Column("action_type")]
        [MaxLength(50)]
        public string ActionType { get; set; } = string.Empty;

        /// <summary>Action status: PENDING, IN_PROGRESS, COMPLETED, FAILED, CANCELLED</summary>
        [Required]
        [Column("action_status")]
        [MaxLength(30)]
        public string ActionStatus { get; set; } = "PENDING";

        /// <summary>Trigger condition that caused this action</summary>
        [Required]
        [Column("trigger_condition")]
        [MaxLength(100)]
        public string TriggerCondition { get; set; } = string.Empty;

        /// <summary>Trigger description</summary>
        [Column("trigger_description")]
        [MaxLength(500)]
        public string? TriggerDescription { get; set; }

        /// <summary>Escalation tier: OBSERVATION, TECHNICAL_NUDGE, OPERATIONS_ESCALATION, COMPLIANCE_NOTICE, EXECUTIVE_NOTICE, REGULATORY_READINESS</summary>
        [Required]
        [Column("escalation_tier")]
        [MaxLength(30)]
        public string EscalationTier { get; set; } = "OBSERVATION";

        /// <summary>Escalation level (0-5)</summary>
        [Column("escalation_level")]
        public int EscalationLevel { get; set; } = 0;

        /// <summary>SLA hours for this tier</summary>
        [Column("sla_hours")]
        public int SlaHours { get; set; } = 24;

        /// <summary>SLA deadline</summary>
        [Column("sla_deadline")]
        public DateTime? SlaDeadline { get; set; }

        /// <summary>SLA breached</summary>
        [Column("sla_breached")]
        public bool SlaBreached { get; set; } = false;

        /// <summary>When action was triggered</summary>
        [Required]
        [Column("triggered_at")]
        public DateTime TriggeredAt { get; set; }

        /// <summary>When action was started</summary>
        [Column("started_at")]
        public DateTime? StartedAt { get; set; }

        /// <summary>When action was completed</summary>
        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        /// <summary>Action reference</summary>
        [Column("action_reference")]
        [MaxLength(100)]
        public string? ActionReference { get; set; }

        /// <summary>Amount involved</summary>
        [Column("amount")]
        [Precision(38, 4)]
        public decimal? Amount { get; set; }

        /// <summary>Currency code (ISO 4217)</summary>
        [Column("currency")]
        [MaxLength(3)]
        public string? Currency { get; set; }

        /// <summary>Posting demand notice reference</summary>
        [Column("posting_demand_reference")]
        [MaxLength(100)]
        public string? PostingDemandReference { get; set; }

        /// <summary>Posting demand sent at</summary>
        [Column("posting_demand_sent_at")]
        public DateTime? PostingDemandSentAt { get; set; }

        /// <summary>Posting demand acknowledged</summary>
        [Column("posting_demand_acknowledged")]
        public bool PostingDemandAcknowledged { get; set; } = false;

        /// <summary>Posting demand acknowledged at</summary>
        [Column("posting_demand_ack_at")]
        public DateTime? PostingDemandAckAt { get; set; }

        /// <summary>Withdrawal instruction reference</summary>
        [Column("withdrawal_instruction_reference")]
        [MaxLength(100)]
        public string? WithdrawalInstructionReference { get; set; }

        /// <summary>Withdrawal instruction prepared at</summary>
        [Column("withdrawal_instruction_prepared_at")]
        public DateTime? WithdrawalInstructionPreparedAt { get; set; }

        /// <summary>Withdrawal executed</summary>
        [Column("withdrawal_executed")]
        public bool WithdrawalExecuted { get; set; } = false;

        /// <summary>Withdrawal executed at</summary>
        [Column("withdrawal_executed_at")]
        public DateTime? WithdrawalExecutedAt { get; set; }

        /// <summary>Treasury ops escalation reference</summary>
        [Column("treasury_escalation_reference")]
        [MaxLength(100)]
        public string? TreasuryEscalationReference { get; set; }

        /// <summary>Treasury ops escalation sent at</summary>
        [Column("treasury_escalation_sent_at")]
        public DateTime? TreasuryEscalationSentAt { get; set; }

        /// <summary>Regulator evidence bundle reference</summary>
        [Column("regulator_evidence_reference")]
        [MaxLength(100)]
        public string? RegulatorEvidenceReference { get; set; }

        /// <summary>Regulator evidence bundle prepared at</summary>
        [Column("regulator_evidence_prepared_at")]
        public DateTime? RegulatorEvidencePreparedAt { get; set; }

        /// <summary>Regulator submission ready</summary>
        [Column("regulator_submission_ready")]
        public bool RegulatorSubmissionReady { get; set; } = false;

        /// <summary>Regulator submission requires human gate</summary>
        [Column("human_gate_required")]
        public bool HumanGateRequired { get; set; } = false;

        /// <summary>Human gate actor</summary>
        [Column("human_gate_actor")]
        [MaxLength(100)]
        public string? HumanGateActor { get; set; }

        /// <summary>Human gate acknowledged</summary>
        [Column("human_gate_acknowledged")]
        public bool HumanGateAcknowledged { get; set; } = false;

        /// <summary>Human gate acknowledged at</summary>
        [Column("human_gate_ack_at")]
        public DateTime? HumanGateAckAt { get; set; }

        /// <summary>Forensic pack reference</summary>
        [Column("forensic_pack_reference")]
        [MaxLength(100)]
        public string? ForensicPackReference { get; set; }

        /// <summary>Forensic pack generated at</summary>
        [Column("forensic_pack_generated_at")]
        public DateTime? ForensicPackGeneratedAt { get; set; }

        /// <summary>Bank contact method: API, EMAIL, MT199, SWIFT_GPI, PHONE</summary>
        [Column("bank_contact_method")]
        [MaxLength(30)]
        public string? BankContactMethod { get; set; }

        /// <summary>Bank contact reference</summary>
        [Column("bank_contact_reference")]
        [MaxLength(100)]
        public string? BankContactReference { get; set; }

        /// <summary>Bank response received</summary>
        [Column("bank_response_received")]
        public bool BankResponseReceived { get; set; } = false;

        /// <summary>Bank response at</summary>
        [Column("bank_response_at")]
        public DateTime? BankResponseAt { get; set; }

        /// <summary>Bank response classification: CONFIRMED_DELAY, COMPLIANCE_REVIEW, UNEXPLAINED_NON_RESPONSE, DENIAL</summary>
        [Column("bank_response_classification")]
        [MaxLength(50)]
        public string? BankResponseClassification { get; set; }

        /// <summary>Bank response summary</summary>
        [Column("bank_response_summary")]
        [MaxLength(1000)]
        public string? BankResponseSummary { get; set; }

        /// <summary>Next action scheduled</summary>
        [Column("next_action_scheduled")]
        public DateTime? NextActionScheduled { get; set; }

        /// <summary>Next action type</summary>
        [Column("next_action_type")]
        [MaxLength(50)]
        public string? NextActionType { get; set; }

        /// <summary>Auto-escalation enabled</summary>
        [Column("auto_escalation_enabled")]
        public bool AutoEscalationEnabled { get; set; } = true;

        /// <summary>LICK signature for action</summary>
        [Column("lick_signature")]
        [MaxLength(512)]
        public string? LickSignature { get; set; }

        /// <summary>LICK timestamp</summary>
        [Column("lick_timestamp")]
        public DateTime? LickTimestamp { get; set; }

        /// <summary>Evidence hash (SHA256)</summary>
        [Column("evidence_hash")]
        [MaxLength(64)]
        public string? EvidenceHash { get; set; }

        /// <summary>Audit trail hash</summary>
        [Column("audit_trail_hash")]
        [MaxLength(64)]
        public string? AuditTrailHash { get; set; }

        /// <summary>Action result summary</summary>
        [Column("result_summary")]
        [MaxLength(1000)]
        public string? ResultSummary { get; set; }

        /// <summary>Error message if failed</summary>
        [Column("error_message")]
        [MaxLength(1000)]
        public string? ErrorMessage { get; set; }

        /// <summary>Additional metadata (JSON)</summary>
        [Column("metadata_json", TypeName = "nvarchar(max)")]
        public string? MetadataJson { get; set; }

        /// <summary>Record creation timestamp</summary>
        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        /// <summary>User/system that created this record</summary>
        [Column("created_by")]
        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        /// <summary>Last update timestamp</summary>
        [Column("updated_at")]
        public DateTime? UpdatedAt { get; set; }

        /// <summary>User/system that last updated this record</summary>
        [Column("updated_by")]
        [MaxLength(100)]
        public string? UpdatedBy { get; set; }

        /// <summary>Row version for optimistic concurrency</summary>
        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }

        /// <summary>Navigation property to LedgerTruthEvent</summary>
        [ForeignKey(nameof(LedgerTruthEventId))]
        public virtual LedgerTruthEventEntity? LedgerTruthEvent { get; set; }

        /// <summary>Navigation property to ShadowLedgerMapping</summary>
        [ForeignKey(nameof(ShadowLedgerMappingId))]
        public virtual ShadowLedgerMappingEntity? ShadowLedgerMapping { get; set; }
    }

    /// <summary>
    /// Sentinel enforcement action types
    /// </summary>
    public static class SentinelActionTypes
    {
        public const string POSTING_DEMAND = "POSTING_DEMAND";
        public const string TREASURY_ESCALATION = "TREASURY_ESCALATION";
        public const string WITHDRAWAL_PREP = "WITHDRAWAL_PREP";
        public const string WITHDRAWAL_EXECUTE = "WITHDRAWAL_EXECUTE";
        public const string FORENSIC_PACK = "FORENSIC_PACK";
        public const string REGULATOR_BRIEF = "REGULATOR_BRIEF";
        public const string REGULATOR_SUBMISSION = "REGULATOR_SUBMISSION";
        public const string BANK_CONTACT = "BANK_CONTACT";
        public const string COMPLIANCE_NOTICE = "COMPLIANCE_NOTICE";
        public const string EXECUTIVE_NOTICE = "EXECUTIVE_NOTICE";

        public static readonly string[] AllTypes = new[]
        {
            POSTING_DEMAND, TREASURY_ESCALATION, WITHDRAWAL_PREP, WITHDRAWAL_EXECUTE,
            FORENSIC_PACK, REGULATOR_BRIEF, REGULATOR_SUBMISSION, BANK_CONTACT,
            COMPLIANCE_NOTICE, EXECUTIVE_NOTICE
        };
    }

    /// <summary>
    /// Sentinel action statuses
    /// </summary>
    public static class SentinelActionStatus
    {
        public const string PENDING = "PENDING";
        public const string IN_PROGRESS = "IN_PROGRESS";
        public const string COMPLETED = "COMPLETED";
        public const string FAILED = "FAILED";
        public const string CANCELLED = "CANCELLED";
        public const string AWAITING_HUMAN_GATE = "AWAITING_HUMAN_GATE";
        public const string AWAITING_BANK_RESPONSE = "AWAITING_BANK_RESPONSE";
    }

    /// <summary>
    /// Trigger conditions for Sentinel actions
    /// </summary>
    public static class SentinelTriggerConditions
    {
        public const string ACK_WITHOUT_POSTING = "ACK_WITHOUT_POSTING";
        public const string T_PLUS_0_BREACH = "T_PLUS_0_BREACH";
        public const string T_PLUS_1_BREACH = "T_PLUS_1_BREACH";
        public const string LEDGER_MISMATCH = "LEDGER_MISMATCH";
        public const string REPEAT_PATTERN = "REPEAT_PATTERN";
        public const string VISIBILITY_SUPPRESSION = "VISIBILITY_SUPPRESSION";
        public const string BALANCE_HOLD = "BALANCE_HOLD";
        public const string UNAUTHORIZED_DRAW = "UNAUTHORIZED_DRAW";
        public const string SLA_BREACH = "SLA_BREACH";
        public const string MANUAL_TRIGGER = "MANUAL_TRIGGER";

        public static readonly string[] AllConditions = new[]
        {
            ACK_WITHOUT_POSTING, T_PLUS_0_BREACH, T_PLUS_1_BREACH, LEDGER_MISMATCH,
            REPEAT_PATTERN, VISIBILITY_SUPPRESSION, BALANCE_HOLD, UNAUTHORIZED_DRAW,
            SLA_BREACH, MANUAL_TRIGGER
        };
    }

    /// <summary>
    /// Bank response classifications
    /// </summary>
    public static class BankResponseClassifications
    {
        public const string CONFIRMED_DELAY = "CONFIRMED_DELAY";
        public const string COMPLIANCE_REVIEW = "COMPLIANCE_REVIEW";
        public const string UNEXPLAINED_NON_RESPONSE = "UNEXPLAINED_NON_RESPONSE";
        public const string DENIAL = "DENIAL";
        public const string POSTED = "POSTED";
        public const string INVESTIGATION = "INVESTIGATION";
    }
}
