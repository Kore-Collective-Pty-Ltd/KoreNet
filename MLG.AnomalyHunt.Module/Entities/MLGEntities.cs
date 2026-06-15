using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace MLG.AnomalyHunt.Module.Entities
{
    /// <summary>
    /// Account entity for MLG Anomaly Hunt canonical data model
    /// Represents bank accounts including IOLTA/Trust accounts
    /// </summary>
    [Table("mlg_accounts")]
    public class MLGAccountEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string AccountId { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string BankCode { get; set; } = string.Empty;

        [Required]
        [MaxLength(200)]
        public string EntityName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string AccountToken { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string AccountType { get; set; } = string.Empty;

        [Required]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string Status { get; set; } = "ACTIVE";

        [MaxLength(11)]
        public string? SwiftCode { get; set; }

        [MaxLength(50)]
        public string? RoutingNumber { get; set; }

        [MaxLength(34)]
        public string? IBAN { get; set; }

        [MaxLength(200)]
        public string? AccountHolderName { get; set; }

        [MaxLength(200)]
        public string? AttorneyName { get; set; }

        public bool IsIOLTA { get; set; }

        public bool IsTrustAccount { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column(TypeName = "jsonb")]
        public string? MetadataJson { get; set; }
    }

    /// <summary>
    /// Transaction entity for MLG Anomaly Hunt canonical data model
    /// Represents individual financial transactions
    /// </summary>
    [Table("mlg_transactions")]
    public class MLGTransactionEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string TransactionId { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string BankCode { get; set; } = string.Empty;

        [Required]
        public long AccountId { get; set; }

        [ForeignKey("AccountId")]
        public MLGAccountEntity? Account { get; set; }

        [Required]
        [MaxLength(10)]
        public string Direction { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "numeric(18,2)")]
        public decimal Amount { get; set; }

        [Required]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        public DateTime? ValueDate { get; set; }

        public DateTime? BookingDate { get; set; }

        [MaxLength(500)]
        public string? Narrative { get; set; }

        [MaxLength(200)]
        public string? CounterpartyName { get; set; }

        [MaxLength(64)]
        public string? CounterpartyAccount { get; set; }

        [MaxLength(11)]
        public string? CounterpartySwift { get; set; }

        [Column(TypeName = "jsonb")]
        public string? ReferenceIdsJson { get; set; }

        [MaxLength(36)]
        public string? UETR { get; set; }

        [MaxLength(22)]
        public string? IMAD { get; set; }

        [MaxLength(22)]
        public string? OMAD { get; set; }

        [MaxLength(15)]
        public string? ACHTraceNumber { get; set; }

        [MaxLength(35)]
        public string? SEPAEndToEndId { get; set; }

        [MaxLength(64)]
        public string? InternalTxnId { get; set; }

        [MaxLength(16)]
        public string? MT103Reference { get; set; }

        [MaxLength(35)]
        public string? PACS008MsgId { get; set; }

        [MaxLength(50)]
        public string? TransactionStatus { get; set; }

        public bool IsSettlementRelated { get; set; }

        public bool IsTenderRelated { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        [Column(TypeName = "jsonb")]
        public string? MetadataJson { get; set; }

        public ICollection<MLGStatusEventEntity> StatusEvents { get; set; } = new List<MLGStatusEventEntity>();
        public ICollection<MLGCreditEntity> Credits { get; set; } = new List<MLGCreditEntity>();
        public ICollection<MLGRejectionEntity> Rejections { get; set; } = new List<MLGRejectionEntity>();
        public ICollection<MLGNotificationEntity> Notifications { get; set; } = new List<MLGNotificationEntity>();
    }

    /// <summary>
    /// Status event entity for tracking transaction lifecycle events
    /// </summary>
    [Table("mlg_status_events")]
    public class MLGStatusEventEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        public long TransactionId { get; set; }

        [ForeignKey("TransactionId")]
        public MLGTransactionEntity? Transaction { get; set; }

        [Required]
        [MaxLength(50)]
        public string Source { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        public DateTime EventTimeUtc { get; set; }

        [Required]
        [MaxLength(64)]
        public string RawPayloadHash { get; set; } = string.Empty;

        [MaxLength(500)]
        public string? RawPayloadLocation { get; set; }

        [MaxLength(100)]
        public string? GpiStatus { get; set; }

        [MaxLength(100)]
        public string? BankInternalStatus { get; set; }

        [Column(TypeName = "jsonb")]
        public string? EventDataJson { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Notification entity for tracking credit/reject notifications
    /// </summary>
    [Table("mlg_notifications")]
    public class MLGNotificationEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string NotificationId { get; set; } = string.Empty;

        public long? TransactionId { get; set; }

        [ForeignKey("TransactionId")]
        public MLGTransactionEntity? Transaction { get; set; }

        public long? AccountId { get; set; }

        [ForeignKey("AccountId")]
        public MLGAccountEntity? Account { get; set; }

        [Required]
        [MaxLength(30)]
        public string Channel { get; set; } = string.Empty;

        [Required]
        public DateTime NotifyTimeUtc { get; set; }

        [Required]
        [MaxLength(30)]
        public string NotifyType { get; set; } = string.Empty;

        [MaxLength(500)]
        public string? EvidencePointer { get; set; }

        [MaxLength(100)]
        public string? MessageId { get; set; }

        [MaxLength(200)]
        public string? Subject { get; set; }

        [MaxLength(100)]
        public string? Sender { get; set; }

        [MaxLength(100)]
        public string? Recipient { get; set; }

        public bool IsVerified { get; set; }

        [Column(TypeName = "jsonb")]
        public string? NotificationDataJson { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Rejection entity for tracking transaction rejections/reversals
    /// </summary>
    [Table("mlg_rejections")]
    public class MLGRejectionEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string RejectionId { get; set; } = string.Empty;

        [Required]
        public long TransactionId { get; set; }

        [ForeignKey("TransactionId")]
        public MLGTransactionEntity? Transaction { get; set; }

        [Required]
        public DateTime RejectTimeUtc { get; set; }

        [MaxLength(10)]
        public string? RejectCode { get; set; }

        [MaxLength(500)]
        public string? RejectReason { get; set; }

        [Required]
        [MaxLength(50)]
        public string Source { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string RawPayloadHash { get; set; } = string.Empty;

        [MaxLength(500)]
        public string? RawPayloadLocation { get; set; }

        [MaxLength(30)]
        public string? RejectionType { get; set; }

        [Column(TypeName = "jsonb")]
        public string? RejectionDataJson { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Credit entity for tracking credit events (posted/provisional/suspense/gpi_received)
    /// </summary>
    [Table("mlg_credits")]
    public class MLGCreditEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string CreditId { get; set; } = string.Empty;

        [Required]
        public long TransactionId { get; set; }

        [ForeignKey("TransactionId")]
        public MLGTransactionEntity? Transaction { get; set; }

        [Required]
        public DateTime CreditTimeUtc { get; set; }

        [Required]
        [MaxLength(30)]
        public string CreditType { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string Source { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string RawPayloadHash { get; set; } = string.Empty;

        [MaxLength(500)]
        public string? RawPayloadLocation { get; set; }

        [Column(TypeName = "numeric(18,2)")]
        public decimal? CreditAmount { get; set; }

        [MaxLength(3)]
        public string? Currency { get; set; }

        public bool IsProvisional { get; set; }

        public bool IsSuspense { get; set; }

        public bool IsPosted { get; set; }

        public bool IsGpiReceived { get; set; }

        [Column(TypeName = "jsonb")]
        public string? CreditDataJson { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Evidence artifact entity for storing case evidence with LICK/UV/Omnivision signatures
    /// </summary>
    [Table("mlg_evidence_artifacts")]
    public class MLGEvidenceArtifactEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string ArtifactId { get; set; } = string.Empty;

        [Required]
        public long CaseId { get; set; }

        [ForeignKey("CaseId")]
        public MLGCaseEntity? Case { get; set; }

        [Required]
        [MaxLength(50)]
        public string ArtifactType { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string Hash { get; set; } = string.Empty;

        [Required]
        [MaxLength(500)]
        public string StoragePointer { get; set; } = string.Empty;

        [Column(TypeName = "jsonb")]
        public string? LICKSignaturesJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? UVVerificationsJson { get; set; }

        [MaxLength(64)]
        public string? OmnivisionTraceId { get; set; }

        [MaxLength(64)]
        public string? BlockchainAnchorHash { get; set; }

        [MaxLength(200)]
        public string? BlockchainAnchorTxId { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        [Column(TypeName = "jsonb")]
        public string? MetadataJson { get; set; }
    }

    /// <summary>
    /// Case entity for detected anomalies
    /// </summary>
    [Table("mlg_cases")]
    public class MLGCaseEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string CaseId { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string BankCode { get; set; } = string.Empty;

        [Required]
        [MaxLength(100)]
        public string BankName { get; set; } = string.Empty;

        [Required]
        [MaxLength(64)]
        public string AccountToken { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "numeric(18,2)")]
        public decimal Amount { get; set; }

        [Required]
        [MaxLength(3)]
        public string Currency { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string ScenarioType { get; set; } = string.Empty;

        [Required]
        public int Severity { get; set; }

        [Required]
        [MaxLength(30)]
        public string Status { get; set; } = "DETECTED";

        public long? TransactionId { get; set; }

        [ForeignKey("TransactionId")]
        public MLGTransactionEntity? Transaction { get; set; }

        [MaxLength(36)]
        public string? UETR { get; set; }

        [MaxLength(22)]
        public string? IMAD { get; set; }

        [MaxLength(22)]
        public string? OMAD { get; set; }

        [MaxLength(15)]
        public string? ACHTraceNumber { get; set; }

        [MaxLength(16)]
        public string? MT103Reference { get; set; }

        [MaxLength(1000)]
        public string? ExplanationSummary { get; set; }

        [Column(TypeName = "jsonb")]
        public string? KeyIdentifiersJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? MatchedConditionsJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? UnmatchedConditionsJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? TimelineJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? CustodyEvidenceJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? RejectionEvidenceJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? MissingNoticeEvidenceJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? BankAskJson { get; set; }

        public DateTime DetectedAt { get; set; } = DateTime.UtcNow;

        public DateTime? ResolvedAt { get; set; }

        [MaxLength(500)]
        public string? ResolutionNotes { get; set; }

        [MaxLength(500)]
        public string? CaseFolderPath { get; set; }

        [MaxLength(500)]
        public string? CaseSummaryPdfPath { get; set; }

        [MaxLength(500)]
        public string? EvidenceBundlePath { get; set; }

        [Column(TypeName = "jsonb")]
        public string? LICKManifestSignaturesJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? UVVerificationReportJson { get; set; }

        [MaxLength(64)]
        public string? OmnivisionChainId { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

        public ICollection<MLGEvidenceArtifactEntity> EvidenceArtifacts { get; set; } = new List<MLGEvidenceArtifactEntity>();
        public ICollection<MLGCaseTimelineEventEntity> TimelineEvents { get; set; } = new List<MLGCaseTimelineEventEntity>();
    }

    /// <summary>
    /// Case timeline event entity for ordered case events
    /// </summary>
    [Table("mlg_case_timeline_events")]
    public class MLGCaseTimelineEventEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string EventId { get; set; } = string.Empty;

        [Required]
        public long CaseId { get; set; }

        [ForeignKey("CaseId")]
        public MLGCaseEntity? Case { get; set; }

        [Required]
        public int EventOrder { get; set; }

        [Required]
        public DateTime EventTimeUtc { get; set; }

        [Required]
        [MaxLength(50)]
        public string EventType { get; set; } = string.Empty;

        [Required]
        [MaxLength(50)]
        public string Source { get; set; } = string.Empty;

        [MaxLength(500)]
        public string? Description { get; set; }

        [MaxLength(64)]
        public string? SourceHash { get; set; }

        [Column(TypeName = "jsonb")]
        public string? EventDataJson { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Correlation record for tracking identifier matches
    /// </summary>
    [Table("mlg_correlations")]
    public class MLGCorrelationEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string CorrelationId { get; set; } = string.Empty;

        [Required]
        public long SourceTransactionId { get; set; }

        [Required]
        public long TargetTransactionId { get; set; }

        [Required]
        [MaxLength(30)]
        public string CorrelationType { get; set; } = string.Empty;

        [Required]
        [Column(TypeName = "numeric(5,4)")]
        public decimal ConfidenceScore { get; set; }

        [MaxLength(500)]
        public string? MatchExplanation { get; set; }

        [Column(TypeName = "jsonb")]
        public string? MatchDetailsJson { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Ingestion job tracking entity
    /// </summary>
    [Table("mlg_ingestion_jobs")]
    public class MLGIngestionJobEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string JobId { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string BankCode { get; set; } = string.Empty;

        [Required]
        [MaxLength(30)]
        public string SourceType { get; set; } = string.Empty;

        [Required]
        [MaxLength(500)]
        public string SourcePath { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string Status { get; set; } = "PENDING";

        public int RecordsProcessed { get; set; }

        public int RecordsFailed { get; set; }

        public int RecordsSkipped { get; set; }

        public DateTime StartedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        [MaxLength(1000)]
        public string? ErrorMessage { get; set; }

        [Column(TypeName = "jsonb")]
        public string? JobMetadataJson { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }

    /// <summary>
    /// Detection run tracking entity
    /// </summary>
    [Table("mlg_detection_runs")]
    public class MLGDetectionRunEntity
    {
        [Key]
        public long Id { get; set; }

        [Required]
        [MaxLength(64)]
        public string RunId { get; set; } = string.Empty;

        [Required]
        [MaxLength(20)]
        public string DetectorType { get; set; } = string.Empty;

        [MaxLength(20)]
        public string? BankCodeFilter { get; set; }

        public DateTime WindowStart { get; set; }

        public DateTime WindowEnd { get; set; }

        [Required]
        [MaxLength(20)]
        public string Status { get; set; } = "RUNNING";

        public int TransactionsAnalyzed { get; set; }

        public int CasesDetected { get; set; }

        public int TotalCasesDetected { get; set; }

        public int IOLTALimboCases { get; set; }

        public int SilentCreditRejectCases { get; set; }

        public int Severity5Count { get; set; }

        public int Severity4Count { get; set; }

        public int Severity3Count { get; set; }

        public DateTime StartedAt { get; set; }

        public DateTime? CompletedAt { get; set; }

        [MaxLength(1000)]
        public string? ErrorMessage { get; set; }

        [Column(TypeName = "jsonb")]
        public string? RunConfigJson { get; set; }

        [Column(TypeName = "jsonb")]
        public string? RunSummaryJson { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    }
}
