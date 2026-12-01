using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using Microsoft.EntityFrameworkCore;

namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Universal Microsoft 365 approval request. Carries sequential, parallel,
    /// four-eyes, multi-stage, delegated, conditional and domain approvals
    /// (treasury, production configuration, banking, settlement, sovereign
    /// governance, emergency change) with durable workflow state.
    /// </summary>
    [Table("m365_approval_request", Schema = "teams")]
    [Index(nameof(Status), nameof(CreatedAt), Name = "IX_m365_approval_request_status_created")]
    [Index(nameof(ExpiresAt), Name = "IX_m365_approval_request_expires")]
    [Index(nameof(ConfigurationId), Name = "IX_m365_approval_request_configuration")]
    [Index(nameof(RequestingAgentId), Name = "IX_m365_approval_request_agent")]
    [Index(nameof(CorrelationId), Name = "IX_m365_approval_request_correlation")]
    public class TeamsM365ApprovalRequestEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        /// <summary>Human-facing approval reference (e.g. KAPR-2026-000123).</summary>
        [Required]
        [Column("reference")]
        [MaxLength(32)]
        public string Reference { get; set; } = string.Empty;

        /// <summary>Idempotency key — duplicate submissions map to one request.</summary>
        [Required]
        [Column("dedup_key")]
        [MaxLength(128)]
        public string DedupKey { get; set; } = string.Empty;

        [Required]
        [Column("title")]
        [MaxLength(256)]
        public string Title { get; set; } = string.Empty;

        [Column("details")]
        [MaxLength(4000)]
        public string? Details { get; set; }

        [Required]
        [Column("configuration_id")]
        [MaxLength(128)]
        public string ConfigurationId { get; set; } = string.Empty;

        [Column("configuration_sha256")]
        [MaxLength(64)]
        public string? ConfigurationSha256 { get; set; }

        [Required]
        [Column("environment")]
        [MaxLength(32)]
        public string Environment { get; set; } = "PRODUCTION";

        /// <summary>See <see cref="M365ApprovalTypes"/>.</summary>
        [Required]
        [Column("approval_type")]
        [MaxLength(40)]
        public string ApprovalType { get; set; } = string.Empty;

        [Required]
        [Column("four_eyes_required")]
        public bool FourEyesRequired { get; set; }

        [Required]
        [Column("requesting_agent_id")]
        [MaxLength(64)]
        public string RequestingAgentId { get; set; } = string.Empty;

        [Column("requesting_agent_name")]
        [MaxLength(128)]
        public string? RequestingAgentName { get; set; }

        [Column("requested_by_aad_id")]
        [MaxLength(128)]
        public string? RequestedByAadId { get; set; }

        [Column("requested_by_display_name")]
        [MaxLength(256)]
        public string? RequestedByDisplayName { get; set; }

        /// <summary>Originating conversation context (Copilot/Teams) for status callbacks.</summary>
        [Column("conversation_ref_json")]
        public string? ConversationRefJson { get; set; }

        /// <summary>Stages snapshot used for conditional evaluation and audit.</summary>
        [Required]
        [Column("spec_json")]
        public string SpecJson { get; set; } = string.Empty;

        [Required]
        [Column("current_stage_index")]
        public int CurrentStageIndex { get; set; }

        /// <summary>See <see cref="M365ApprovalStatusCodes"/>.</summary>
        [Required]
        [Column("status")]
        public int Status { get; set; }

        /// <summary>SHA-256 over the canonical request specification.</summary>
        [Required]
        [Column("request_hash")]
        [MaxLength(64)]
        public string RequestHash { get; set; } = string.Empty;

        /// <summary>Head of the hash-chained audit trail.</summary>
        [Column("audit_head_hash")]
        [MaxLength(64)]
        public string? AuditHeadHash { get; set; }

        /// <summary>HMAC-bound token issued on terminal approval for workflow resumption.</summary>
        [Column("resume_token")]
        [MaxLength(128)]
        public string? ResumeToken { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [Column("causation_id")]
        public Guid? CausationId { get; set; }

        [Required]
        [Column("created_at")]
        public DateTime CreatedAt { get; set; }

        [Column("expires_at")]
        public DateTime? ExpiresAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("final_status_reason")]
        [MaxLength(1024)]
        public string? FinalStatusReason { get; set; }

        [Column("row_version")]
        [Timestamp]
        public byte[]? RowVersion { get; set; }
    }

    /// <summary>A single stage inside a universal approval request.</summary>
    [Table("m365_approval_stage", Schema = "teams")]
    [Index(nameof(RequestId), nameof(StageIndex), IsUnique = true, Name = "IX_m365_approval_stage_request_index")]
    [Index(nameof(Status), Name = "IX_m365_approval_stage_status")]
    public class TeamsM365ApprovalStageEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("request_id")]
        public Guid RequestId { get; set; }

        [Required]
        [Column("stage_index")]
        public int StageIndex { get; set; }

        [Required]
        [Column("name")]
        [MaxLength(128)]
        public string Name { get; set; } = string.Empty;

        /// <summary>all | quorum | any — how approver decisions complete the stage.</summary>
        [Required]
        [Column("mode")]
        [MaxLength(16)]
        public string Mode { get; set; } = "all";

        [Required]
        [Column("quorum")]
        public int Quorum { get; set; } = 1;

        /// <summary>JSON array of {aadId, displayName, role, delegates[]} approver refs.</summary>
        [Required]
        [Column("approvers_json")]
        public string ApproversJson { get; set; } = "[]";

        /// <summary>Optional activation condition ({field, equals}) evaluated on entry.</summary>
        [Column("condition_json")]
        public string? ConditionJson { get; set; }

        /// <summary>See <see cref="M365ApprovalStageStatusCodes"/>.</summary>
        [Required]
        [Column("status")]
        public int Status { get; set; }

        [Column("activated_at")]
        public DateTime? ActivatedAt { get; set; }

        [Column("completed_at")]
        public DateTime? CompletedAt { get; set; }

        [Column("teams_team_id")]
        [MaxLength(128)]
        public string? TeamsTeamId { get; set; }

        [Column("teams_channel_id")]
        [MaxLength(128)]
        public string? TeamsChannelId { get; set; }

        [Column("teams_message_id")]
        [MaxLength(128)]
        public string? TeamsMessageId { get; set; }

        [Column("teams_web_url")]
        [MaxLength(1024)]
        public string? TeamsWebUrl { get; set; }

        [ForeignKey(nameof(RequestId))]
        public virtual TeamsM365ApprovalRequestEntity? Request { get; set; }
    }

    /// <summary>An authenticated approver decision against one stage.</summary>
    [Table("m365_approval_decision", Schema = "teams")]
    [Index(nameof(RequestId), nameof(StageId), nameof(ActorAadId), IsUnique = true, Name = "IX_m365_approval_decision_unique_actor")]
    public class TeamsM365ApprovalDecisionEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("request_id")]
        public Guid RequestId { get; set; }

        [Required]
        [Column("stage_id")]
        public Guid StageId { get; set; }

        [Required]
        [Column("actor_aad_id")]
        [MaxLength(128)]
        public string ActorAadId { get; set; } = string.Empty;

        [Column("actor_display_name")]
        [MaxLength(256)]
        public string? ActorDisplayName { get; set; }

        /// <summary>1=APPROVE, 2=REJECT, 3=REQUEST_CHANGES.</summary>
        [Required]
        [Column("decision")]
        public int Decision { get; set; }

        [Column("comment")]
        [MaxLength(2000)]
        public string? Comment { get; set; }

        /// <summary>Set when the actor decided on behalf of a listed approver.</summary>
        [Column("delegated_for_aad_id")]
        [MaxLength(128)]
        public string? DelegatedForAadId { get; set; }

        /// <summary>SHA-256 over request|stage|actor|decision|comment|decidedAt — verifiable record.</summary>
        [Required]
        [Column("decision_hash")]
        [MaxLength(64)]
        public string DecisionHash { get; set; } = string.Empty;

        [Required]
        [Column("decided_at")]
        public DateTime DecidedAt { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [ForeignKey(nameof(StageId))]
        public virtual TeamsM365ApprovalStageEntity? Stage { get; set; }
    }

    /// <summary>Hash-chained, cryptographically verifiable audit events.</summary>
    [Table("m365_approval_audit", Schema = "teams")]
    [Index(nameof(RequestId), nameof(Sequence), IsUnique = true, Name = "IX_m365_approval_audit_request_seq")]
    [Index(nameof(CorrelationId), Name = "IX_m365_approval_audit_correlation")]
    public class TeamsM365ApprovalAuditEntity
    {
        [Key]
        [Column("id")]
        public Guid Id { get; set; }

        [Required]
        [Column("request_id")]
        public Guid RequestId { get; set; }

        [Required]
        [Column("seq")]
        public long Sequence { get; set; }

        [Required]
        [Column("event_type")]
        [MaxLength(64)]
        public string EventType { get; set; } = string.Empty;

        [Column("actor_aad_id")]
        [MaxLength(128)]
        public string? ActorAadId { get; set; }

        [Column("payload_json")]
        public string? PayloadJson { get; set; }

        [Required]
        [Column("prev_hash")]
        [MaxLength(64)]
        public string PrevHash { get; set; } = string.Empty;

        [Required]
        [Column("event_hash")]
        [MaxLength(64)]
        public string EventHash { get; set; } = string.Empty;

        [Required]
        [Column("timestamp_utc")]
        public DateTime TimestampUtc { get; set; }

        [Column("correlation_id")]
        public Guid? CorrelationId { get; set; }

        [ForeignKey(nameof(RequestId))]
        public virtual TeamsM365ApprovalRequestEntity? Request { get; set; }
    }

    /// <summary>Universal approval type identifiers.</summary>
    public static class M365ApprovalTypes
    {
        public const string Single = "single";
        public const string Sequential = "sequential";
        public const string Parallel = "parallel";
        public const string FourEyes = "fourEyes";
        public const string MultiStage = "multiStage";
        public const string Delegated = "delegated";
        public const string Conditional = "conditional";
        public const string TreasuryAuthorization = "treasuryAuthorization";
        public const string ProductionConfiguration = "productionConfiguration";
        public const string BankingOperation = "bankingOperation";
        public const string SettlementAuthorization = "settlementAuthorization";
        public const string SovereignGovernance = "sovereignGovernance";
        public const string EmergencyChange = "emergencyChange";

        public static readonly string[] All =
        {
            Single, Sequential, Parallel, FourEyes, MultiStage, Delegated, Conditional,
            TreasuryAuthorization, ProductionConfiguration, BankingOperation,
            SettlementAuthorization, SovereignGovernance, EmergencyChange,
        };

        /// <summary>Categories that force four-eyes in PRODUCTION.</summary>
        public static readonly string[] GovernedCategories =
        {
            TreasuryAuthorization, ProductionConfiguration, BankingOperation,
            SettlementAuthorization, SovereignGovernance, EmergencyChange,
        };
    }

    /// <summary>Universal approval request status codes.</summary>
    public static class M365ApprovalStatusCodes
    {
        public const int Pending = 0;
        public const int Approved = 1;
        public const int Rejected = 2;
        public const int Expired = 3;
        public const int Cancelled = 4;
        public const int ChangesRequested = 5;
        public const int Revoked = 6;
    }

    /// <summary>Universal approval stage status codes.</summary>
    public static class M365ApprovalStageStatusCodes
    {
        public const int Waiting = 0;
        public const int Active = 1;
        public const int Approved = 2;
        public const int Rejected = 3;
        public const int Skipped = 4;
        public const int Expired = 5;
        public const int ChangesRequested = 6;
    }
}
