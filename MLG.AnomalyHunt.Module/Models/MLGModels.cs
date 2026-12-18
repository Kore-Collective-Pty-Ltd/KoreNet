using System;
using System.Collections.Generic;

namespace MLG.AnomalyHunt.Module.Models
{
    /// <summary>
    /// Scenario types for MLG Banking Anomaly detection
    /// </summary>
    public enum MLGScenarioType
    {
        /// <summary>
        /// Scenario A: IOLTA Limbo / Bank-Held Block
        /// Bank held funds "in limbo" destined for/through lawyer trust (IOLTA) 
        /// such that settlement/tender could not occur
        /// </summary>
        IOLTA_LIMBO = 1,

        /// <summary>
        /// Scenario B: Silent Credit -> Reject
        /// Bank credited funds (posted OR internal/provisional/suspense), 
        /// then rejected/reversed WITHOUT notifying the lawyer/beneficiary 
        /// of either the credit or the rejection
        /// </summary>
        SILENT_CREDIT_REJECT = 2
    }

    /// <summary>
    /// Credit types for transaction credits
    /// </summary>
    public enum CreditType
    {
        POSTED,
        PROVISIONAL,
        SUSPENSE,
        GPI_RECEIVED,
        INTERNAL_CREDIT,
        PENDING_REVIEW
    }

    /// <summary>
    /// Rejection types for transaction rejections
    /// </summary>
    public enum RejectionType
    {
        RETURN,
        REVERSAL,
        RECALL,
        CHARGEBACK,
        REJECT,
        RTN,
        RETURN_CODE
    }

    /// <summary>
    /// Notification channels
    /// </summary>
    public enum NotificationChannel
    {
        EMAIL,
        APP_PUSH,
        STATEMENT,
        ADVICE_MT910,
        SMS,
        PORTAL,
        API_WEBHOOK
    }

    /// <summary>
    /// Notification types
    /// </summary>
    public enum NotificationType
    {
        CREDIT,
        REJECT,
        HOLD,
        RELEASE,
        PENDING,
        CONFIRMATION
    }

    /// <summary>
    /// Case severity levels
    /// </summary>
    public enum CaseSeverity
    {
        /// <summary>
        /// Severity 5: credit exists + reject exists + no notice (Scenario B)
        /// </summary>
        CRITICAL = 5,

        /// <summary>
        /// Severity 4: custody indicators + limbo > threshold (Scenario A)
        /// </summary>
        HIGH = 4,

        /// <summary>
        /// Severity 3: partial indicators, needs review
        /// </summary>
        MEDIUM = 3,

        /// <summary>
        /// Severity 2: potential anomaly, low confidence
        /// </summary>
        LOW = 2,

        /// <summary>
        /// Severity 1: informational only
        /// </summary>
        INFO = 1
    }

    /// <summary>
    /// Case status
    /// </summary>
    public enum CaseStatus
    {
        DETECTED,
        UNDER_REVIEW,
        EVIDENCE_GATHERED,
        ESCALATED,
        BANK_CONTACTED,
        AWAITING_RESPONSE,
        RESOLVED,
        CLOSED,
        FALSE_POSITIVE
    }

    /// <summary>
    /// Correlation type for identifier matching
    /// </summary>
    public enum CorrelationType
    {
        UETR_EXACT,
        IMAD_OMAD_EXACT,
        ACH_TRACE_EXACT,
        SEPA_E2E_EXACT,
        INTERNAL_TXN_ID_EXACT,
        MT103_REF_EXACT,
        FUZZY_AMOUNT_DATE_COUNTERPARTY
    }

    /// <summary>
    /// Detection result for a single transaction analysis
    /// </summary>
    public class DetectionResult
    {
        public string TransactionId { get; set; } = string.Empty;
        public bool IsAnomaly { get; set; }
        public MLGScenarioType? ScenarioType { get; set; }
        public CaseSeverity Severity { get; set; }
        public List<DetectionCondition> MatchedConditions { get; set; } = new();
        public List<DetectionCondition> UnmatchedConditions { get; set; } = new();
        public string? ExplanationSummary { get; set; }
        public CustodyEvidence? CustodyEvidence { get; set; }
        public RejectionEvidence? RejectionEvidence { get; set; }
        public MissingNoticeEvidence? MissingNoticeEvidence { get; set; }
        public List<TimelineEvent> Timeline { get; set; } = new();
    }

    /// <summary>
    /// Detection condition with evaluation result
    /// </summary>
    public class DetectionCondition
    {
        public string ConditionId { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public bool IsMet { get; set; }
        public string? EvidencePointer { get; set; }
        public string? EvaluationDetails { get; set; }
    }

    /// <summary>
    /// Evidence of custody/credit
    /// </summary>
    public class CustodyEvidence
    {
        public DateTime? CreditTimestamp { get; set; }
        public CreditType? CreditType { get; set; }
        public string? GpiMilestone { get; set; }
        public string? BankInternalStatus { get; set; }
        public string? SourceDocument { get; set; }
        public string? SourceHash { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? Description { get; set; }
    }

    /// <summary>
    /// Evidence of rejection
    /// </summary>
    public class RejectionEvidence
    {
        public DateTime? RejectTimestamp { get; set; }
        public RejectionType? RejectionType { get; set; }
        public string? RejectCode { get; set; }
        public string? RejectReason { get; set; }
        public string? SourceDocument { get; set; }
        public string? SourceHash { get; set; }
        public string? Description { get; set; }
    }

    /// <summary>
    /// Evidence of missing notification
    /// </summary>
    public class MissingNoticeEvidence
    {
        public bool CreditNoticeExpected { get; set; }
        public bool CreditNoticeFound { get; set; }
        public DateTime? CreditNoticeSLADeadline { get; set; }
        public bool RejectNoticeExpected { get; set; }
        public bool RejectNoticeFound { get; set; }
        public DateTime? RejectNoticeSLADeadline { get; set; }
        public List<string> SearchedChannels { get; set; } = new();
        public List<string> SearchedSources { get; set; } = new();
        public string? Description { get; set; }
    }

    /// <summary>
    /// Timeline event for case documentation
    /// </summary>
    public class TimelineEvent
    {
        public int Order { get; set; }
        public DateTime Timestamp { get; set; }
        public string EventType { get; set; } = string.Empty;
        public string Source { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string? SourceHash { get; set; }
        public Dictionary<string, object>? EventData { get; set; }
    }

    /// <summary>
    /// Bank ask section for case documentation
    /// </summary>
    public class BankAsk
    {
        public string BankName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public List<BankAskItem> AskItems { get; set; } = new();
        public string? ContactInstructions { get; set; }
    }

    /// <summary>
    /// Individual bank ask item
    /// </summary>
    public class BankAskItem
    {
        public string Question { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public string? ReferenceId { get; set; }
        public string? ExpectedResponse { get; set; }
    }

    /// <summary>
    /// Case summary for output
    /// </summary>
    public class CaseSummary
    {
        public string CaseId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string AccountToken { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public MLGScenarioType ScenarioType { get; set; }
        public CaseSeverity Severity { get; set; }
        public CaseStatus Status { get; set; }
        public KeyIdentifiers KeyIdentifiers { get; set; } = new();
        public List<TimelineEvent> Timeline { get; set; } = new();
        public CustodyEvidence? CustodyEvidence { get; set; }
        public RejectionEvidence? RejectionEvidence { get; set; }
        public MissingNoticeEvidence? MissingNoticeEvidence { get; set; }
        public BankAsk? BankAsk { get; set; }
        public DateTime DetectedAt { get; set; }
        public string? CaseFolderPath { get; set; }
    }

    /// <summary>
    /// Key identifiers for a case
    /// </summary>
    public class KeyIdentifiers
    {
        public string? UETR { get; set; }
        public string? IMAD { get; set; }
        public string? OMAD { get; set; }
        public string? ACHTraceNumber { get; set; }
        public string? SEPAEndToEndId { get; set; }
        public string? MT103Reference { get; set; }
        public string? PACS008MsgId { get; set; }
        public string? InternalTxnId { get; set; }
        public List<string> OtherReferences { get; set; } = new();
    }

    /// <summary>
    /// LICK signature record
    /// </summary>
    public class LICKSignature
    {
        public string Variant { get; set; } = string.Empty;
        public string SignerId { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public string Algorithm { get; set; } = "HMAC-SHA256";
        public string? KeyId { get; set; }
    }

    /// <summary>
    /// UV verification record
    /// </summary>
    public class UVVerification
    {
        public string Variant { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public DateTime VerifiedAt { get; set; }
        public string? VerificationHash { get; set; }
        public string? VerificationDetails { get; set; }
    }

    /// <summary>
    /// Omnivision trace record
    /// </summary>
    public class OmnivisionTrace
    {
        public string TraceId { get; set; } = string.Empty;
        public string ChainId { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public List<OmnivisionEvent> Events { get; set; } = new();
        public string? ImmutableHash { get; set; }
    }

    /// <summary>
    /// Omnivision event
    /// </summary>
    public class OmnivisionEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string? ArtifactId { get; set; }
        public string? ArtifactHash { get; set; }
        public Dictionary<string, object>? EventData { get; set; }
    }

    /// <summary>
    /// Evidence pack for a case
    /// </summary>
    public class EvidencePack
    {
        public string PackId { get; set; } = string.Empty;
        public string CaseId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public List<EvidenceArtifact> Artifacts { get; set; } = new();
        public EvidenceManifest Manifest { get; set; } = new();
        public List<LICKSignature> LICKSignatures { get; set; } = new();
        public List<UVVerification> UVVerifications { get; set; } = new();
        public OmnivisionTrace? OmnivisionTrace { get; set; }
    }

    /// <summary>
    /// Evidence artifact
    /// </summary>
    public class EvidenceArtifact
    {
        public string ArtifactId { get; set; } = string.Empty;
        public string ArtifactType { get; set; } = string.Empty;
        public string Hash { get; set; } = string.Empty;
        public string StoragePointer { get; set; } = string.Empty;
        public long SizeBytes { get; set; }
        public string? MimeType { get; set; }
        public DateTime CreatedAt { get; set; }
        public Dictionary<string, object>? Metadata { get; set; }
    }

    /// <summary>
    /// Evidence manifest
    /// </summary>
    public class EvidenceManifest
    {
        public string ManifestId { get; set; } = string.Empty;
        public string ManifestHash { get; set; } = string.Empty;
        public int ArtifactCount { get; set; }
        public long TotalSizeBytes { get; set; }
        public DateTime GeneratedAt { get; set; }
        public List<string> ArtifactHashes { get; set; } = new();
    }

    /// <summary>
    /// Ingestion request
    /// </summary>
    public class IngestionRequest
    {
        public string BankCode { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public string SourcePath { get; set; } = string.Empty;
        public DateTime? WindowStart { get; set; }
        public DateTime? WindowEnd { get; set; }
        public Dictionary<string, object>? Options { get; set; }
    }

    /// <summary>
    /// Ingestion result
    /// </summary>
    public class IngestionResult
    {
        public string JobId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int RecordsProcessed { get; set; }
        public int RecordsFailed { get; set; }
        public int RecordsSkipped { get; set; }
        public List<string> Errors { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    /// <summary>
    /// Detection request
    /// </summary>
    public class DetectionRequest
    {
        public MLGScenarioType? ScenarioFilter { get; set; }
        public string? BankCodeFilter { get; set; }
        public DateTime WindowStart { get; set; }
        public DateTime WindowEnd { get; set; }
        public bool GenerateEvidencePacks { get; set; } = true;
        public Dictionary<string, object>? Options { get; set; }
    }

    /// <summary>
    /// Detection run result
    /// </summary>
    public class DetectionRunResult
    {
        public string RunId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime WindowStart { get; set; }
        public DateTime WindowEnd { get; set; }
        public int TransactionsAnalyzed { get; set; }
        public int CasesDetected { get; set; }
        public int TotalCasesDetected { get; set; }
        public int IOLTALimboCasesDetected { get; set; }
        public int SilentCreditRejectCasesDetected { get; set; }
        public Dictionary<CaseSeverity, int> SeverityCounts { get; set; } = new();
        public List<MLG.AnomalyHunt.Module.Entities.MLGCaseEntity> DetectedCases { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    /// <summary>
    /// Case index entry for CSV export
    /// </summary>
    public class CaseIndexEntry
    {
        public string CaseId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountToken { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string ScenarioType { get; set; } = string.Empty;
        public int Severity { get; set; }
        public string Status { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string? ACHTraceNumber { get; set; }
        public string? MT103Reference { get; set; }
        public string? ExplanationSummary { get; set; }
        public DateTime DetectedAt { get; set; }
        public string? CaseFolderPath { get; set; }
    }

    /// <summary>
    /// Sentinel event for anomaly detection
    /// </summary>
    public class PaymentAnomalyDetectedEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string EventType { get; set; } = "PaymentAnomalyDetected";
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string CaseId { get; set; } = string.Empty;
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string ScenarioType { get; set; } = string.Empty;
        public int Severity { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string? ACHTraceNumber { get; set; }
        public string? MT103Reference { get; set; }
        public DateTime DetectedAt { get; set; }
        public string? ExplanationSummary { get; set; }
        public Dictionary<string, object>? EventData { get; set; }
    }

    /// <summary>
    /// Omnivision event for evidence pack creation
    /// </summary>
    public class EvidencePackCreatedEvent
    {
        public string EventId { get; set; } = string.Empty;
        public string EventType { get; set; } = "EvidencePackCreated";
        public DateTime Timestamp { get; set; } = DateTime.UtcNow;
        public string CaseId { get; set; } = string.Empty;
        public string PackId { get; set; } = string.Empty;
        public int ArtifactCount { get; set; }
        public string ManifestHash { get; set; } = string.Empty;
        public int LICKSignatureCount { get; set; }
        public int UVVerificationCount { get; set; }
        public string? OmnivisionTraceId { get; set; }
        public string? CaseFolderPath { get; set; }
        public DateTime CreatedAt { get; set; }
        public Dictionary<string, object>? EventData { get; set; }
    }
}
