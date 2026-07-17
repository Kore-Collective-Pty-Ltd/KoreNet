using System;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Sentinel.Inbound.Module.Data.Entities;

/// <summary>
/// Core entity for Sentinel Inbound Non-Posted incidents.
/// Tracks settlement confirmed but not posted funds.
/// TRIGGER: SENTINEL-INBOUND-NONPOSTED-001
/// </summary>
[Table("sentinel_inbound_incidents")]
public class SentinelInboundIncidentEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("incident_id")]
    [MaxLength(100)]
    public string IncidentId { get; set; } = string.Empty;

    [Required]
    [Column("kore_id")]
    [MaxLength(34)]
    public string KoreId { get; set; } = string.Empty;

    [Column("uetr")]
    [MaxLength(36)]
    public string? Uetr { get; set; }

    [Column("trn")]
    [MaxLength(50)]
    public string? Trn { get; set; }

    [Required]
    [Column("source")]
    [MaxLength(50)]
    public string Source { get; set; } = "KORENET_TRACE";

    [Required]
    [Column("amount", TypeName = "numeric(18,4)")]
    public decimal Amount { get; set; }

    [Required]
    [Column("currency")]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    [Column("beneficiary_name")]
    [MaxLength(255)]
    public string? BeneficiaryName { get; set; }

    [Column("beneficiary_account")]
    [MaxLength(50)]
    public string? BeneficiaryAccount { get; set; }

    [Column("beneficiary_iban")]
    [MaxLength(34)]
    public string? BeneficiaryIban { get; set; }

    [Column("beneficiary_bank")]
    [MaxLength(255)]
    public string? BeneficiaryBank { get; set; }

    [Column("beneficiary_bic")]
    [MaxLength(11)]
    public string? BeneficiaryBic { get; set; }

    [Required]
    [Column("bank_brand")]
    [MaxLength(50)]
    public string BankBrand { get; set; } = "OTHER";

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "PENDING";

    [Required]
    [Column("settlement_confirmed")]
    public bool SettlementConfirmed { get; set; }

    [Column("settlement_confirmed_at_utc")]
    public DateTime? SettlementConfirmedAtUtc { get; set; }

    [Required]
    [Column("ledger_posted")]
    public bool LedgerPosted { get; set; }

    [Column("ledger_posted_at_utc")]
    public DateTime? LedgerPostedAtUtc { get; set; }

    [Required]
    [Column("reject_returned")]
    public bool RejectReturned { get; set; }

    [Column("reject_returned_at_utc")]
    public DateTime? RejectReturnedAtUtc { get; set; }

    [Required]
    [Column("freeze_notice_served")]
    public bool FreezeNoticeServed { get; set; }

    [Column("freeze_notice_served_at_utc")]
    public DateTime? FreezeNoticeServedAtUtc { get; set; }

    [Required]
    [Column("ops_confirmed_received")]
    public bool OpsConfirmedReceived { get; set; }

    [Required]
    [Column("is_treasury_or_large_value")]
    public bool IsTreasuryOrLargeValue { get; set; }

    [Required]
    [Column("is_same_bank_treasury")]
    public bool IsSameBankTreasury { get; set; }

    [Column("sla_category")]
    [MaxLength(50)]
    public string? SlaCategory { get; set; }

    [Required]
    [Column("is_armed")]
    public bool IsArmed { get; set; }

    [Column("armed_at_utc")]
    public DateTime? ArmedAtUtc { get; set; }

    [Column("sla_due_at_utc")]
    public DateTime? SlaDueAtUtc { get; set; }

    [Column("sla_minutes")]
    public int? SlaMinutes { get; set; }

    [Required]
    [Column("is_violation")]
    public bool IsViolation { get; set; }

    [Column("violation_detected_at_utc")]
    public DateTime? ViolationDetectedAtUtc { get; set; }

    [Required]
    [Column("escalation_level")]
    public int EscalationLevel { get; set; }

    [Column("l1_escalated_at_utc")]
    public DateTime? L1EscalatedAtUtc { get; set; }

    [Column("l2_escalated_at_utc")]
    public DateTime? L2EscalatedAtUtc { get; set; }

    [Required]
    [Column("regulator_pack_ready")]
    public bool RegulatorPackReady { get; set; }

    [Column("regulator_pack_ready_at_utc")]
    public DateTime? RegulatorPackReadyAtUtc { get; set; }

    [Column("inferred_ledger_location")]
    [MaxLength(100)]
    public string? InferredLedgerLocation { get; set; }

    [Column("ledger_inference_confidence")]
    public double? LedgerInferenceConfidence { get; set; }

    [Column("narrative_change_count")]
    public int NarrativeChangeCount { get; set; }

    [Column("contradiction_count")]
    public int ContradictionCount { get; set; }

    [Column("raw_payload_json")]
    public string? RawPayloadJson { get; set; }

    [Column("evidence_chain_head_hash")]
    [MaxLength(64)]
    public string? EvidenceChainHeadHash { get; set; }

    [Column("resolution_type")]
    [MaxLength(50)]
    public string? ResolutionType { get; set; }

    [Column("resolved_at_utc")]
    public DateTime? ResolvedAtUtc { get; set; }

    [Column("resolution_notes")]
    [MaxLength(2000)]
    public string? ResolutionNotes { get; set; }

    [Required]
    [Column("occurred_at_utc")]
    public DateTime OccurredAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [Column("updated_at_utc")]
    public DateTime? UpdatedAtUtc { get; set; }

    [Column("row_version")]
    [Timestamp]
    public byte[]? RowVersion { get; set; }

    public ICollection<SentinelInboundTransitionEntity> Transitions { get; set; } = new List<SentinelInboundTransitionEntity>();
    public ICollection<SentinelInboundEvidenceEntity> Evidence { get; set; } = new List<SentinelInboundEvidenceEntity>();
    public ICollection<SentinelInboundNarrativeEntity> Narratives { get; set; } = new List<SentinelInboundNarrativeEntity>();
    public ICollection<SentinelInboundEscalationEntity> Escalations { get; set; } = new List<SentinelInboundEscalationEntity>();
    public ICollection<SentinelRegulatorBriefingEntity> RegulatorBriefings { get; set; } = new List<SentinelRegulatorBriefingEntity>();
    public ICollection<SentinelSubmissionEntity> Submissions { get; set; } = new List<SentinelSubmissionEntity>();
}

/// <summary>
/// Tracks state transitions for incidents.
/// </summary>
[Table("sentinel_inbound_transitions")]
public class SentinelInboundTransitionEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("from_status")]
    [MaxLength(50)]
    public string FromStatus { get; set; } = string.Empty;

    [Required]
    [Column("to_status")]
    [MaxLength(50)]
    public string ToStatus { get; set; } = string.Empty;

    [Column("trigger")]
    [MaxLength(100)]
    public string? Trigger { get; set; }

    [Column("triggered_by")]
    [MaxLength(255)]
    public string? TriggeredBy { get; set; }

    [Column("notes")]
    [MaxLength(2000)]
    public string? Notes { get; set; }

    [Column("data_hash")]
    [MaxLength(64)]
    public string? DataHash { get; set; }

    [Required]
    [Column("transitioned_at_utc")]
    public DateTime TransitionedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Stores immutable evidence for incidents.
/// </summary>
[Table("sentinel_inbound_evidence")]
public class SentinelInboundEvidenceEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("evidence_id")]
    [MaxLength(100)]
    public string EvidenceId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("evidence_type")]
    [MaxLength(50)]
    public string EvidenceType { get; set; } = string.Empty;

    [Column("description")]
    [MaxLength(500)]
    public string? Description { get; set; }

    [Column("collected_by")]
    [MaxLength(255)]
    public string? CollectedBy { get; set; }

    [Required]
    [Column("content_json")]
    public string ContentJson { get; set; } = "{}";

    [Required]
    [Column("content_hash")]
    [MaxLength(64)]
    public string ContentHash { get; set; } = string.Empty;

    [Column("previous_hash")]
    [MaxLength(64)]
    public string? PreviousHash { get; set; }

    [Column("chain_position")]
    public int ChainPosition { get; set; }

    [Column("blob_uri")]
    [MaxLength(500)]
    public string? BlobUri { get; set; }

    [Column("lick_signature")]
    [MaxLength(512)]
    public string? LickSignature { get; set; }

    [Required]
    [Column("is_immutable")]
    public bool IsImmutable { get; set; } = true;

    [Required]
    [Column("collected_at_utc")]
    public DateTime CollectedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Captures narratives from various sources for contradiction detection.
/// Anti-gaslight engine storage.
/// </summary>
[Table("sentinel_inbound_narratives")]
public class SentinelInboundNarrativeEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("narrative_id")]
    [MaxLength(100)]
    public string NarrativeId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("kore_id")]
    [MaxLength(34)]
    public string KoreId { get; set; } = string.Empty;

    [Required]
    [Column("source")]
    [MaxLength(50)]
    public string Source { get; set; } = string.Empty;

    [Column("actor_name")]
    [MaxLength(255)]
    public string? ActorName { get; set; }

    [Column("actor_role")]
    [MaxLength(100)]
    public string? ActorRole { get; set; }

    [Required]
    [Column("bank_brand")]
    [MaxLength(50)]
    public string BankBrand { get; set; } = "OTHER";

    [Required]
    [Column("channel")]
    [MaxLength(50)]
    public string Channel { get; set; } = string.Empty;

    [Required]
    [Column("text")]
    public string Text { get; set; } = string.Empty;

    [Required]
    [Column("normalized_text")]
    public string NormalizedText { get; set; } = string.Empty;

    [Required]
    [Column("text_hash")]
    [MaxLength(64)]
    public string TextHash { get; set; } = string.Empty;

    [Required]
    [Column("captured_at_utc")]
    public DateTime CapturedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }

    public ICollection<SentinelNarrativeChangeEntity> Changes { get; set; } = new List<SentinelNarrativeChangeEntity>();
}

/// <summary>
/// Tracks detected narrative changes and contradictions.
/// </summary>
[Table("sentinel_narrative_changes")]
public class SentinelNarrativeChangeEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("change_id")]
    [MaxLength(100)]
    public string ChangeId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("previous_narrative_id")]
    public long PreviousNarrativeId { get; set; }

    [Required]
    [Column("current_narrative_id")]
    public long CurrentNarrativeId { get; set; }

    [Required]
    [Column("change_type")]
    [MaxLength(50)]
    public string ChangeType { get; set; } = string.Empty;

    [Required]
    [Column("confidence_score")]
    public double ConfidenceScore { get; set; }

    [Column("lexical_diff")]
    public string? LexicalDiff { get; set; }

    [Column("detected_patterns_json")]
    public string? DetectedPatternsJson { get; set; }

    [Required]
    [Column("triggered_escalation")]
    public bool TriggeredEscalation { get; set; }

    [Required]
    [Column("detected_at_utc")]
    public DateTime DetectedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [ForeignKey(nameof(PreviousNarrativeId))]
    public SentinelInboundNarrativeEntity? PreviousNarrative { get; set; }

    [ForeignKey(nameof(CurrentNarrativeId))]
    public SentinelInboundNarrativeEntity? CurrentNarrative { get; set; }
}

/// <summary>
/// Tracks escalation actions taken.
/// </summary>
[Table("sentinel_inbound_escalations")]
public class SentinelInboundEscalationEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("escalation_id")]
    [MaxLength(100)]
    public string EscalationId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("level")]
    public int Level { get; set; }

    [Required]
    [Column("trigger_reason")]
    [MaxLength(100)]
    public string TriggerReason { get; set; } = string.Empty;

    [Column("routing_target")]
    [MaxLength(255)]
    public string? RoutingTarget { get; set; }

    [Column("routing_target_name")]
    [MaxLength(255)]
    public string? RoutingTargetName { get; set; }

    [Column("routing_target_email")]
    [MaxLength(255)]
    public string? RoutingTargetEmail { get; set; }

    [Column("notification_channels_json")]
    public string? NotificationChannelsJson { get; set; }

    [Column("message_subject")]
    [MaxLength(500)]
    public string? MessageSubject { get; set; }

    [Column("message_body")]
    public string? MessageBody { get; set; }

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "PENDING";

    [Column("sent_at_utc")]
    public DateTime? SentAtUtc { get; set; }

    [Column("acknowledged_at_utc")]
    public DateTime? AcknowledgedAtUtc { get; set; }

    [Column("acknowledged_by")]
    [MaxLength(255)]
    public string? AcknowledgedBy { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [Column("updated_at_utc")]
    public DateTime? UpdatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Stores bank ledger inferences.
/// </summary>
[Table("sentinel_bank_ledger_inferences")]
public class SentinelBankLedgerInferenceEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("inference_id")]
    [MaxLength(100)]
    public string InferenceId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("ledger_type")]
    [MaxLength(100)]
    public string LedgerType { get; set; } = string.Empty;

    [Required]
    [Column("confidence_score")]
    public double ConfidenceScore { get; set; }

    [Column("basis")]
    [MaxLength(500)]
    public string? Basis { get; set; }

    [Column("evidence_json")]
    public string? EvidenceJson { get; set; }

    [Required]
    [Column("inferred_at_utc")]
    public DateTime InferredAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
}

/// <summary>
/// Stores regulator briefings per bank.
/// </summary>
[Table("sentinel_regulator_briefings")]
public class SentinelRegulatorBriefingEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("briefing_id")]
    [MaxLength(100)]
    public string BriefingId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("bank_brand")]
    [MaxLength(50)]
    public string BankBrand { get; set; } = string.Empty;

    [Required]
    [Column("regulator_name")]
    [MaxLength(255)]
    public string RegulatorName { get; set; } = string.Empty;

    [Column("regulator_frameworks")]
    [MaxLength(500)]
    public string? RegulatorFrameworks { get; set; }

    [Column("frameworks")]
    [MaxLength(500)]
    public string? Frameworks { get; set; }

    [Required]
    [Column("briefing_json")]
    public string BriefingJson { get; set; } = "{}";

    [Column("briefing_json_blob_uri")]
    [MaxLength(500)]
    public string? BriefingJsonBlobUri { get; set; }

    [Required]
    [Column("briefing_json_hash")]
    [MaxLength(64)]
    public string BriefingJsonHash { get; set; } = string.Empty;

    [Column("pdf_blob_uri")]
    [MaxLength(500)]
    public string? PdfBlobUri { get; set; }

    [Column("pdf_hash")]
    [MaxLength(64)]
    public string? PdfHash { get; set; }

    [Column("evidence_chain_head_hash")]
    [MaxLength(64)]
    public string? EvidenceChainHeadHash { get; set; }

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "GENERATED";

    [Required]
    [Column("generated_at_utc")]
    public DateTime GeneratedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Tracks submission kits and their status.
/// </summary>
[Table("sentinel_submissions")]
public class SentinelSubmissionEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("submission_id")]
    [MaxLength(100)]
    public string SubmissionId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    public long IncidentId { get; set; }

    [Required]
    [Column("bank_brand")]
    [MaxLength(50)]
    public string BankBrand { get; set; } = string.Empty;

    [Required]
    [Column("mode")]
    [MaxLength(50)]
    public string Mode { get; set; } = "PREPARE_ONLY";

    [Required]
    [Column("status")]
    [MaxLength(50)]
    public string Status { get; set; } = "PREPARED";

    [Required]
    [Column("prepared_at_utc")]
    public DateTime PreparedAtUtc { get; set; }

    [Column("submitted_at_utc")]
    public DateTime? SubmittedAtUtc { get; set; }

    [Column("human_ack_at_utc")]
    public DateTime? HumanAckAtUtc { get; set; }

    [Column("human_ack_by")]
    [MaxLength(255)]
    public string? HumanAckBy { get; set; }

    [Required]
    [Column("requires_human_ack")]
    public bool RequiresHumanAck { get; set; } = true;

    [Column("email_to")]
    [MaxLength(500)]
    public string? EmailTo { get; set; }

    [Column("email_cc")]
    [MaxLength(500)]
    public string? EmailCc { get; set; }

    [Column("kit_blob_uri")]
    [MaxLength(500)]
    public string? KitBlobUri { get; set; }

    [Required]
    [Column("kit_sha256")]
    [MaxLength(64)]
    public string KitSha256 { get; set; } = string.Empty;

    [Column("draft_email_blob_uri")]
    [MaxLength(500)]
    public string? DraftEmailBlobUri { get; set; }

    [Column("draft_email_sha256")]
    [MaxLength(64)]
    public string? DraftEmailSha256 { get; set; }

    [Column("regulator_email_to")]
    [MaxLength(500)]
    public string? RegulatorEmailTo { get; set; }

    [Column("regulator_email_cc")]
    [MaxLength(500)]
    public string? RegulatorEmailCc { get; set; }

    [Column("internal_ops_email_to")]
    [MaxLength(500)]
    public string? InternalOpsEmailTo { get; set; }

    [Column("internal_compliance_email_to")]
    [MaxLength(500)]
    public string? InternalComplianceEmailTo { get; set; }

    [Column("sent_message_id")]
    [MaxLength(255)]
    public string? SentMessageId { get; set; }

    [Column("webhook_response_json")]
    public string? WebhookResponseJson { get; set; }

    [Column("ticket_id")]
    [MaxLength(100)]
    public string? TicketId { get; set; }

    [Column("last_error")]
    [MaxLength(2000)]
    public string? LastError { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }

    [Column("updated_at_utc")]
    public DateTime? UpdatedAtUtc { get; set; }

    [ForeignKey(nameof(IncidentId))]
    public SentinelInboundIncidentEntity? Incident { get; set; }
}

/// <summary>
/// Stores inbound settlement signals.
/// </summary>
[Table("sentinel_inbound_signals")]
public class SentinelInboundSignalEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("event_id")]
    [MaxLength(100)]
    public string EventId { get; set; } = string.Empty;

    [Required]
    [Column("source")]
    [MaxLength(50)]
    public string Source { get; set; } = string.Empty;

    [Required]
    [Column("kore_id")]
    [MaxLength(34)]
    public string KoreId { get; set; } = string.Empty;

    [Column("uetr")]
    [MaxLength(36)]
    public string? Uetr { get; set; }

    [Column("trn")]
    [MaxLength(50)]
    public string? Trn { get; set; }

    [Required]
    [Column("amount", TypeName = "numeric(18,4)")]
    public decimal Amount { get; set; }

    [Required]
    [Column("currency")]
    [MaxLength(3)]
    public string Currency { get; set; } = string.Empty;

    [Column("beneficiary_json")]
    public string? BeneficiaryJson { get; set; }

    [Column("signals_json")]
    public string? SignalsJson { get; set; }

    [Column("classification_hints_json")]
    public string? ClassificationHintsJson { get; set; }

    [Column("raw_payload")]
    public string? RawPayload { get; set; }

    [Column("processed")]
    public bool Processed { get; set; }

    [Column("incident_id")]
    public long? IncidentId { get; set; }

    [Required]
    [Column("occurred_at_utc")]
    public DateTime OccurredAtUtc { get; set; }

    [Required]
    [Column("received_at_utc")]
    public DateTime ReceivedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
}

/// <summary>
/// Stores Shadow Mode state for Sentinel dry-run to live-fire transition.
/// Phase A: Shadow Mode (24-72 hours) - all triggers execute but enforcement is suppressed.
/// </summary>
[Table("sentinel_shadow_mode_states")]
public class SentinelShadowModeStateEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("config_json")]
    public string ConfigJson { get; set; } = "{}";

    [Required]
    [Column("updated_at_utc")]
    public DateTime UpdatedAtUtc { get; set; }
}

/// <summary>
/// Tracks Shadow Mode exit criteria detections.
/// </summary>
[Table("sentinel_shadow_mode_detections")]
public class SentinelShadowModeDetectionEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("detection_id")]
    [MaxLength(100)]
    public string DetectionId { get; set; } = string.Empty;

    [Required]
    [Column("criterion_type")]
    [MaxLength(100)]
    public string CriterionType { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    [MaxLength(100)]
    public string IncidentId { get; set; } = string.Empty;

    [Required]
    [Column("kore_id")]
    [MaxLength(34)]
    public string KoreId { get; set; } = string.Empty;

    [Column("details_json")]
    public string? DetailsJson { get; set; }

    [Required]
    [Column("detected_at_utc")]
    public DateTime DetectedAtUtc { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
}

/// <summary>
/// Stores Live-Fire enforcement state for Sentinel Phase B.
/// Phase B: Live-Fire Enforcement - actual enforcement actions enabled after shadow mode exit criteria met.
/// </summary>
[Table("sentinel_live_fire_states")]
public class SentinelLiveFireStateEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("state_json")]
    public string StateJson { get; set; } = "{}";

    [Required]
    [Column("updated_at_utc")]
    public DateTime UpdatedAtUtc { get; set; }
}

/// <summary>
/// Tracks Live-Fire enforcement actions taken or suppressed.
/// Records whether each enforcement action was actually executed (Live-Fire) or just logged (Shadow).
/// </summary>
[Table("sentinel_live_fire_actions")]
public class SentinelLiveFireActionEntity
{
    [Key]
    [Column("id")]
    public long Id { get; set; }

    [Required]
    [Column("action_id")]
    [MaxLength(100)]
    public string ActionId { get; set; } = string.Empty;

    [Required]
    [Column("incident_id")]
    [MaxLength(100)]
    public string IncidentId { get; set; } = string.Empty;

    [Required]
    [Column("escalation_level")]
    public int EscalationLevel { get; set; }

    [Required]
    [Column("action_type")]
    [MaxLength(100)]
    public string ActionType { get; set; } = string.Empty;

    [Required]
    [Column("was_enforced")]
    public bool WasEnforced { get; set; }

    [Required]
    [Column("mode")]
    [MaxLength(50)]
    public string Mode { get; set; } = "Shadow";

    [Column("details")]
    public string? Details { get; set; }

    [Required]
    [Column("created_at_utc")]
    public DateTime CreatedAtUtc { get; set; }
}
