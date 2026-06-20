using System.Security.Cryptography;
using Sentinel.LedgerFinality.Enums;

namespace Sentinel.LedgerFinality.Entities;

/// <summary>
/// Records ledger state violations - these are events, not issues.
/// Violations trigger automatic escalation without human intervention.
/// </summary>
public class LedgerViolationEvent
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Type of violation</summary>
    public LedgerViolationType ViolationType { get; set; }
    
    /// <summary>Violation code for categorization</summary>
    public required string ViolationCode { get; set; }
    
    /// <summary>Human-readable violation description</summary>
    public required string Description { get; set; }
    
    /// <summary>Violation severity (1-5, 5 being most severe)</summary>
    public int Severity { get; set; }
    
    /// <summary>Expected state at time of violation</summary>
    public LedgerState? ExpectedState { get; set; }
    
    /// <summary>Actual state at time of violation</summary>
    public LedgerState? ActualState { get; set; }
    
    /// <summary>SLA that was breached (if applicable)</summary>
    public string? BreachedSla { get; set; }
    
    /// <summary>SLA deadline that was missed</summary>
    public DateTime? SlaDeadline { get; set; }
    
    /// <summary>How much time past SLA deadline</summary>
    public TimeSpan? SlaOverage { get; set; }
    
    /// <summary>Bank responsible for violation (if applicable)</summary>
    public string? ResponsibleBankCode { get; set; }
    
    /// <summary>Violation detected timestamp</summary>
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Has this violation been acknowledged</summary>
    public bool IsAcknowledged { get; set; }
    
    /// <summary>Acknowledged by (if acknowledged)</summary>
    public string? AcknowledgedBy { get; set; }
    
    /// <summary>Acknowledged timestamp</summary>
    public DateTime? AcknowledgedAt { get; set; }
    
    /// <summary>Has this violation triggered auto-escalation</summary>
    public bool HasTriggeredAutoEscalation { get; set; }
    
    /// <summary>Auto-escalation triggered timestamp</summary>
    public DateTime? AutoEscalationTriggeredAt { get; set; }
    
    /// <summary>Escalation tier at time of violation</summary>
    public int EscalationTierAtViolation { get; set; }
    
    /// <summary>Has regulator bundle been generated</summary>
    public bool HasRegulatorBundle { get; set; }
    
    /// <summary>Regulator bundle ID if generated</summary>
    public Guid? RegulatorBundleId { get; set; }
    
    /// <summary>Evidence JSON supporting the violation</summary>
    public string? EvidenceJson { get; set; }
    
    /// <summary>LICK signature for violation record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of violation record</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Is this violation resolved</summary>
    public bool IsResolved { get; set; }
    
    /// <summary>Resolution description</summary>
    public string? ResolutionDescription { get; set; }
    
    /// <summary>Resolved timestamp</summary>
    public DateTime? ResolvedAt { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
    public RegulatorBundle? RegulatorBundle { get; set; }
}

/// <summary>
/// Phase 4: Regulator Event Bundle
/// Auto-compiled evidence pack for regulatory submission when SLA is breached.
/// </summary>
public class RegulatorBundle
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Bundle status</summary>
    public RegulatorBundleStatus Status { get; set; } = RegulatorBundleStatus.COMPILING;
    
    /// <summary>Target regulator code (e.g., FCA, SEC, SARB)</summary>
    public required string RegulatorCode { get; set; }
    
    /// <summary>Target regulator name</summary>
    public required string RegulatorName { get; set; }
    
    /// <summary>Target bank code (bank being reported)</summary>
    public required string TargetBankCode { get; set; }
    
    /// <summary>Target bank name</summary>
    public required string TargetBankName { get; set; }
    
    /// <summary>Bundle reference number</summary>
    public required string BundleReference { get; set; }
    
    /// <summary>Legal framing statement</summary>
    public required string LegalFraming { get; set; }
    
    /// <summary>Section 1: Full transaction timeline JSON</summary>
    public string? TransactionTimelineJson { get; set; }
    
    /// <summary>Section 2: Settlement proof (UETR/IMAD/OMAD)</summary>
    public string? SettlementProofJson { get; set; }
    
    /// <summary>Section 3: Bank acknowledgements</summary>
    public string? BankAcknowledgementsJson { get; set; }
    
    /// <summary>Section 4: Missing ledger step highlighted</summary>
    public string? MissingLedgerStepJson { get; set; }
    
    /// <summary>Section 5: Posting attestation history</summary>
    public string? PostingAttestationHistoryJson { get; set; }
    
    /// <summary>Section 6: Spendability test results</summary>
    public string? SpendabilityTestResultsJson { get; set; }
    
    /// <summary>Section 7: Narrative lock history</summary>
    public string? NarrativeLockHistoryJson { get; set; }
    
    /// <summary>Section 8: Pattern correlation data</summary>
    public string? PatternCorrelationJson { get; set; }
    
    /// <summary>Complete bundle as canonical JSON</summary>
    public string? CanonicalJson { get; set; }
    
    /// <summary>Signed PDF content (base64)</summary>
    public string? SignedPdfBase64 { get; set; }
    
    /// <summary>PDF hash for verification</summary>
    public string? PdfHash { get; set; }
    
    /// <summary>Bundle compilation started timestamp</summary>
    public DateTime CompilationStartedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Bundle compilation completed timestamp</summary>
    public DateTime? CompilationCompletedAt { get; set; }
    
    /// <summary>Bundle submitted timestamp</summary>
    public DateTime? SubmittedAt { get; set; }
    
    /// <summary>Submission reference from regulator</summary>
    public string? SubmissionReference { get; set; }
    
    /// <summary>Regulator acknowledgement timestamp</summary>
    public DateTime? AcknowledgedAt { get; set; }
    
    /// <summary>Regulator acknowledgement reference</summary>
    public string? AcknowledgementReference { get; set; }
    
    /// <summary>Auto-submission hook URL</summary>
    public string? AutoSubmissionHookUrl { get; set; }
    
    /// <summary>Has auto-submission been attempted</summary>
    public bool AutoSubmissionAttempted { get; set; }
    
    /// <summary>Auto-submission result</summary>
    public string? AutoSubmissionResult { get; set; }
    
    /// <summary>LICK signature for bundle</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of bundle</summary>
    public required string BundleHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
    public ICollection<LedgerViolationEvent> ViolationEvents { get; set; } = new List<LedgerViolationEvent>();
}

/// <summary>
/// Phase 9: Sentinel Auto-Execution Action Log
/// Records all automatic actions taken by Sentinel without human approval.
/// </summary>
public class SentinelAutoActionLog
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Type of auto-action executed</summary>
    public SentinelAutoAction ActionType { get; set; }
    
    /// <summary>Action code for categorization</summary>
    public required string ActionCode { get; set; }
    
    /// <summary>Human-readable action description</summary>
    public required string Description { get; set; }
    
    /// <summary>Trigger that caused this action</summary>
    public required string TriggerType { get; set; }
    
    /// <summary>Trigger event ID</summary>
    public Guid? TriggerEventId { get; set; }
    
    /// <summary>Action initiated timestamp</summary>
    public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Action completed timestamp</summary>
    public DateTime? CompletedAt { get; set; }
    
    /// <summary>Was action successful</summary>
    public bool IsSuccessful { get; set; }
    
    /// <summary>Failure reason if not successful</summary>
    public string? FailureReason { get; set; }
    
    /// <summary>Target entity (bank, regulator, etc.)</summary>
    public string? TargetEntity { get; set; }
    
    /// <summary>Target contact email</summary>
    public string? TargetContactEmail { get; set; }
    
    /// <summary>Action payload JSON</summary>
    public string? ActionPayloadJson { get; set; }
    
    /// <summary>Action result JSON</summary>
    public string? ActionResultJson { get; set; }
    
    /// <summary>Was human notified of this action</summary>
    public bool HumanNotified { get; set; }
    
    /// <summary>Human notification timestamp</summary>
    public DateTime? HumanNotifiedAt { get; set; }
    
    /// <summary>Sentinel operator who was notified</summary>
    public string? NotifiedOperator { get; set; }
    
    /// <summary>Is this action irreversible</summary>
    public bool IsIrreversible { get; set; } = true;
    
    /// <summary>LICK signature for action record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of action record</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}
