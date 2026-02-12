using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;
using System.Security.Cryptography;

namespace Fabric.Data.Entities.SettlementAuthority
{
    /// <summary>
    /// Settlement Event - Records all settlement-related events with deterministic posting
    /// </summary>
    [Table("settlement_authority_events")]
    public class SettlementAuthorityEventEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string EventId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(36)]
        public string? UETR { get; set; }

        [MaxLength(50)]
        public string? TRN { get; set; }

        [MaxLength(50)]
        public string? IMAD { get; set; }

        [MaxLength(50)]
        public string? OMAD { get; set; }

        [Required]
        [MaxLength(50)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string MessageType { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string Rail { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string SourceBank { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? SourceBankSwift { get; set; }

        [Required]
        [MaxLength(100)]
        public string TargetBank { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? TargetBankSwift { get; set; }

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal Amount { get; set; }

        [Required]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string Status { get; set; } = "PENDING";

        [Required]
        [MaxLength(50)]
        public string PostingStatus { get; set; } = "NOT_POSTED";

        public bool BankAckReceived { get; set; }

        public DateTime? BankAckReceivedAt { get; set; }

        public bool InternallyPosted { get; set; }

        public DateTime? InternallyPostedAt { get; set; }

        public bool SyntheticMt910Generated { get; set; }

        public DateTime? SyntheticMt910GeneratedAt { get; set; }

        public bool SyntheticCamtGenerated { get; set; }

        public DateTime? SyntheticCamtGeneratedAt { get; set; }

        public bool PostingDemandEmitted { get; set; }

        public DateTime? PostingDemandEmittedAt { get; set; }

        [MaxLength(50)]
        public string? SlaStatus { get; set; }

        public int? SlaBreachMinutes { get; set; }

        [Column(TypeName = "jsonb")]
        public string? OriginalMessageJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? SyntheticMt910Json { get; set; }

        [Column(TypeName = "jsonb")]
        public string? SyntheticCamtJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? PostingDemandJson { get; set; }

        [MaxLength(128)]
        public string? AuditHash { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [MaxLength(100)]
        public string? UpdatedBy { get; set; }
    }

    /// <summary>
    /// Bank ACK - Records all bank acknowledgments with timestamps
    /// </summary>
    [Table("settlement_authority_bank_acks")]
    public class SettlementAuthorityBankAckEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string AckId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(36)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(36)]
        public string? UETR { get; set; }

        [Required]
        [MaxLength(50)]
        public string AckType { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? BankSwift { get; set; }

        [Required]
        [MaxLength(50)]
        public string AckStatus { get; set; } = string.Empty;

        [MaxLength(100)]
        public string? AckReference { get; set; }

        [MaxLength(50)]
        public string? AckCode { get; set; }

        [MaxLength(500)]
        public string? AckMessage { get; set; }

        [Required]
        [MaxLength(50)]
        public string Rail { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string MessageType { get; set; } = string.Empty;

        [Column(TypeName = "decimal(38,2)")]
        public decimal? Amount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        public DateTime AckReceivedAt { get; set; } = DateTime.UtcNow;

        public bool IsPositiveAck { get; set; }

        public bool IsSettlementFinal { get; set; }

        public bool TriggersDeterministicPosting { get; set; }

        [Column(TypeName = "jsonb")]
        public string? RawAckPayload { get; set; }

        [Column(TypeName = "jsonb")]
        public string? ParsedAckData { get; set; }

        [MaxLength(128)]
        public string? AckHash { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }
    }

    /// <summary>
    /// Ledger Exposure - Maps bank ledger trap states
    /// </summary>
    [Table("settlement_authority_ledger_exposures")]
    public class SettlementAuthorityLedgerExposureEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string ExposureId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(36)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(36)]
        public string? UETR { get; set; }

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? BankSwift { get; set; }

        [Required]
        [MaxLength(100)]
        public string InferredLedgerName { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string TrapState { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string HoldClassification { get; set; } = string.Empty;

        [Column(TypeName = "decimal(38,2)")]
        public decimal? Amount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        public DateTime? SlaBreachTimestamp { get; set; }

        public int? SlaBreachMinutes { get; set; }

        [Column(TypeName = "decimal(5,2)")]
        public decimal? NarrativeContradictionIndex { get; set; }

        [MaxLength(1000)]
        public string? BankNarrative { get; set; }

        [MaxLength(1000)]
        public string? KoreNetNarrative { get; set; }

        [MaxLength(1000)]
        public string? ContradictionDetails { get; set; }

        public bool IsExposureActive { get; set; } = true;

        public DateTime? ExposureResolvedAt { get; set; }

        [MaxLength(500)]
        public string? ResolutionNotes { get; set; }

        [Column(TypeName = "jsonb")]
        public string? EvidenceJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? TimelineJson { get; set; }

        [MaxLength(128)]
        public string? ExposureHash { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }
    }

    /// <summary>
    /// Posting Assertion - KoreNet's authoritative posting record
    /// </summary>
    [Table("settlement_authority_posting_assertions")]
    public class SettlementAuthorityPostingAssertionEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string AssertionId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(36)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(36)]
        public string? UETR { get; set; }

        [Required]
        [MaxLength(50)]
        public string AssertionType { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string AssertionStatus { get; set; } = "ASSERTED";

        [Required]
        [Column(TypeName = "decimal(38,2)")]
        public decimal Amount { get; set; }

        [Required]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string BeneficiaryLedger { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string TreasuryLedger { get; set; } = string.Empty;

        public DateTime AssertedAt { get; set; } = DateTime.UtcNow;

        public bool IsWithdrawalReady { get; set; }

        public DateTime? WithdrawalReadyAt { get; set; }

        [MaxLength(36)]
        public string? BankAckId { get; set; }

        public DateTime? BankAckTimestamp { get; set; }

        public bool BankPostedCredit { get; set; }

        public DateTime? BankPostedCreditAt { get; set; }

        public int SlaThresholdMinutes { get; set; } = 60;

        public bool SlaBreached { get; set; }

        public DateTime? SlaBreachedAt { get; set; }

        [Column(TypeName = "jsonb")]
        public string? PostingDemandJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? SyntheticMt910Json { get; set; }

        [Column(TypeName = "jsonb")]
        public string? TreasuryBookingInstructionJson { get; set; }

        [MaxLength(128)]
        public string? AssertionHash { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [MaxLength(100)]
        public string? UpdatedBy { get; set; }
    }

    /// <summary>
    /// Evidence Pack - Regulator-ready evidence packages
    /// </summary>
    [Table("settlement_authority_evidence_packs")]
    public class SettlementAuthorityEvidencePackEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string PackId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(36)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(36)]
        public string? UETR { get; set; }

        [Required]
        [MaxLength(50)]
        public string PackType { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string TargetRegulator { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string Jurisdiction { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? BankSwift { get; set; }

        [Column(TypeName = "decimal(38,2)")]
        public decimal? Amount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        [Required]
        [MaxLength(50)]
        public string PackStatus { get; set; } = "GENERATED";

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        public bool IsSubmitted { get; set; }

        public DateTime? SubmittedAt { get; set; }

        [MaxLength(100)]
        public string? SubmissionReference { get; set; }

        [MaxLength(500)]
        public string? PdfPath { get; set; }

        [MaxLength(500)]
        public string? JsonPath { get; set; }

        [MaxLength(500)]
        public string? ZipPath { get; set; }

        [Column(TypeName = "jsonb")]
        public string? TimelineJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? AckProofsJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? PostingFailuresJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? ExposureMapJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? LegalAssertionsJson { get; set; }

        [MaxLength(128)]
        public string? PackHash { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [MaxLength(100)]
        public string? UpdatedBy { get; set; }
    }

    /// <summary>
    /// Regulator Case - Tracks regulatory submissions and responses
    /// </summary>
    [Table("settlement_authority_regulator_cases")]
    public class SettlementAuthorityRegulatorCaseEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string CaseId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(36)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(36)]
        public string? UETR { get; set; }

        [MaxLength(36)]
        public string? EvidencePackId { get; set; }

        [Required]
        [MaxLength(50)]
        public string Regulator { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string Jurisdiction { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? BankSwift { get; set; }

        [Column(TypeName = "decimal(38,2)")]
        public decimal? Amount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        [Required]
        [MaxLength(50)]
        public string CaseStatus { get; set; } = "PENDING";

        [Required]
        [MaxLength(50)]
        public string SubmissionMode { get; set; } = "MANUAL_APPROVAL";

        public DateTime? SubmittedAt { get; set; }

        [MaxLength(100)]
        public string? SubmissionReference { get; set; }

        [MaxLength(100)]
        public string? RegulatorCaseNumber { get; set; }

        public DateTime? RegulatorAcknowledgedAt { get; set; }

        [MaxLength(500)]
        public string? RegulatorResponse { get; set; }

        public DateTime? RegulatorRespondedAt { get; set; }

        [MaxLength(50)]
        public string? ResolutionStatus { get; set; }

        public DateTime? ResolvedAt { get; set; }

        [MaxLength(1000)]
        public string? ResolutionNotes { get; set; }

        [Column(TypeName = "jsonb")]
        public string? SubmissionPayloadJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? ResponsePayloadJson { get; set; }

        [MaxLength(128)]
        public string? CaseHash { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [MaxLength(100)]
        public string? UpdatedBy { get; set; }
    }

    /// <summary>
    /// Sentinel Escalation - Tracks escalation ladder progression
    /// </summary>
    [Table("settlement_authority_sentinel_escalations")]
    public class SettlementAuthoritySentinelEscalationEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string EscalationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(36)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(36)]
        public string? UETR { get; set; }

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? BankSwift { get; set; }

        [Column(TypeName = "decimal(38,2)")]
        public decimal? Amount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        [Required]
        public int CurrentTier { get; set; } = 0;

        [Required]
        [MaxLength(50)]
        public string TierName { get; set; } = "OBSERVATION";

        [Required]
        [MaxLength(50)]
        public string TriggerType { get; set; } = string.Empty;

        [MaxLength(500)]
        public string? TriggerReason { get; set; }

        [Required]
        [MaxLength(50)]
        public string EscalationStatus { get; set; } = "ACTIVE";

        public DateTime EscalationStartedAt { get; set; } = DateTime.UtcNow;

        public DateTime? TierStartedAt { get; set; }

        public int TierSlaMinutes { get; set; }

        public DateTime? TierSlaDeadline { get; set; }

        public bool TierSlaBreached { get; set; }

        public DateTime? TierSlaBreachedAt { get; set; }

        public bool HumanGateRequired { get; set; }

        public bool HumanGateAcknowledged { get; set; }

        public DateTime? HumanGateAcknowledgedAt { get; set; }

        [MaxLength(100)]
        public string? HumanGateAcknowledgedBy { get; set; }

        [MaxLength(500)]
        public string? CurrentActions { get; set; }

        [MaxLength(500)]
        public string? NotificationsSent { get; set; }

        public DateTime? EscalationResolvedAt { get; set; }

        [MaxLength(50)]
        public string? ResolutionType { get; set; }

        [MaxLength(1000)]
        public string? ResolutionNotes { get; set; }

        [Column(TypeName = "jsonb")]
        public string? TierHistoryJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? EvidenceJson { get; set; }

        [MaxLength(128)]
        public string? EscalationHash { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [MaxLength(100)]
        public string? UpdatedBy { get; set; }
    }

    /// <summary>
    /// Force Release Notice - Bank-specific force release notices
    /// </summary>
    [Table("settlement_authority_force_release_notices")]
    public class SettlementAuthorityForceReleaseNoticeEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string NoticeId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(36)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [MaxLength(36)]
        public string? UETR { get; set; }

        [MaxLength(36)]
        public string? EscalationId { get; set; }

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? BankSwift { get; set; }

        [Required]
        [MaxLength(50)]
        public string BankCode { get; set; } = string.Empty;

        [Column(TypeName = "decimal(38,2)")]
        public decimal? Amount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        [Required]
        [MaxLength(50)]
        public string NoticeType { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string NoticeStatus { get; set; } = "GENERATED";

        public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;

        public DateTime? SentAt { get; set; }

        public DateTime Deadline { get; set; }

        [MaxLength(500)]
        public string? AckReferences { get; set; }

        [MaxLength(500)]
        public string? SlaBreachDetails { get; set; }

        [MaxLength(1000)]
        public string? DemandedActions { get; set; }

        [MaxLength(500)]
        public string? EscalationPath { get; set; }

        [MaxLength(500)]
        public string? PdfPath { get; set; }

        [MaxLength(500)]
        public string? DocxPath { get; set; }

        [MaxLength(500)]
        public string? JsonPath { get; set; }

        [Column(TypeName = "jsonb")]
        public string? NoticeContentJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? BankContactsJson { get; set; }

        [MaxLength(128)]
        public string? NoticeHash { get; set; }

        [MaxLength(128)]
        public string? EvidenceHash { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [MaxLength(100)]
        public string? UpdatedBy { get; set; }
    }

    /// <summary>
    /// Withdrawal Plan - Multi-bank withdrawal choreography
    /// </summary>
    [Table("settlement_authority_withdrawal_plans")]
    public class SettlementAuthorityWithdrawalPlanEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string PlanId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(34)]
        public string KoreId { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string PlanName { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string Strategy { get; set; } = "SIMULTANEOUS";

        [Required]
        [MaxLength(50)]
        public string PlanStatus { get; set; } = "PLANNED";

        [Column(TypeName = "decimal(38,2)")]
        public decimal TotalAmount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        public int TotalBanks { get; set; }

        public int CompletedBanks { get; set; }

        public int FailedBanks { get; set; }

        public int BlockedBanks { get; set; }

        public DateTime PlannedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ExecutionStartedAt { get; set; }

        public DateTime? ExecutionCompletedAt { get; set; }

        [Column(TypeName = "jsonb")]
        public string? BankTargetsJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? ExecutionSequenceJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? ExecutionLogsJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? AdaptationsJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? AssertionLinksJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? EvidenceLinksJson { get; set; }

        [MaxLength(500)]
        public string? PlaybookPath { get; set; }

        [MaxLength(128)]
        public string? PlanHash { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }

        [MaxLength(100)]
        public string? UpdatedBy { get; set; }
    }

    /// <summary>
    /// Withdrawal Plan Step - Individual steps in a withdrawal plan
    /// </summary>
    [Table("settlement_authority_withdrawal_plan_steps")]
    public class SettlementAuthorityWithdrawalPlanStepEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string StepId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(36)]
        public string PlanId { get; set; } = string.Empty;

        [Required]
        public int StepOrder { get; set; }

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? BankSwift { get; set; }

        [Required]
        [MaxLength(50)]
        public string BankCode { get; set; } = string.Empty;

        [Column(TypeName = "decimal(38,2)")]
        public decimal Amount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        [Required]
        [MaxLength(50)]
        public string StepStatus { get; set; } = "PENDING";

        public DateTime? ScheduledAt { get; set; }

        public DateTime? ExecutedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        public bool IsBlocked { get; set; }

        [MaxLength(500)]
        public string? BlockReason { get; set; }

        public DateTime? BlockedAt { get; set; }

        public bool IsAdapted { get; set; }

        [MaxLength(500)]
        public string? AdaptationReason { get; set; }

        [MaxLength(36)]
        public string? AssertionId { get; set; }

        [MaxLength(36)]
        public string? EvidencePackId { get; set; }

        [Column(TypeName = "jsonb")]
        public string? ExecutionDetailsJson { get; set; }

        [MaxLength(128)]
        public string? StepHash { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Audit Hash - Immutable audit trail with blockchain anchoring
    /// </summary>
    [Table("settlement_authority_audit_hashes")]
    public class SettlementAuthorityAuditHashEntity
    {
        [Key]
        [DatabaseGenerated(DatabaseGeneratedOption.Identity)]
        public long Id { get; set; }

        [Required]
        [MaxLength(36)]
        public string HashId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

        [Required]
        [MaxLength(50)]
        public string EntityType { get; set; } = string.Empty;

        [Required]
        [MaxLength(36)]
        public string EntityId { get; set; } = string.Empty;

        [MaxLength(34)]
        public string? KoreId { get; set; }

        [Required]
        [MaxLength(50)]
        public string HashAlgorithm { get; set; } = "SHA256";

        [Required]
        [MaxLength(128)]
        public string ContentHash { get; set; } = string.Empty;

        [MaxLength(128)]
        public string? PreviousHash { get; set; }

        [MaxLength(128)]
        public string? ChainHash { get; set; }

        public bool IsBlockchainAnchored { get; set; }

        public DateTime? BlockchainAnchoredAt { get; set; }

        [MaxLength(100)]
        public string? BlockchainNetwork { get; set; }

        [MaxLength(100)]
        public string? BlockchainTxHash { get; set; }

        public long? BlockNumber { get; set; }

        [MaxLength(128)]
        public string? LickSignature { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [MaxLength(100)]
        public string? CreatedBy { get; set; }
    }
}
