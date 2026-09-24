using System.Security.Cryptography;
using Sentinel.LedgerFinality.Enums;

namespace Sentinel.LedgerFinality.Entities;

internal static class SecureGuidGenerator
{
    public static Guid Create()
    {
        var bytes = new byte[16];
        RandomNumberGenerator.Fill(bytes);
        return new Guid(bytes);
    }
}

/// <summary>
/// Phase 2: Posting Attestation Enforcement
/// External accountability mechanism requiring banks to attest to posting status.
/// Silence = refusal. Refusal = escalation trigger. Absence after SLA = violation.
/// </summary>
public class PostingAttestation
{
    public Guid Id { get; set; } = SecureGuidGenerator.Create();
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Bank BIC/SWIFT code providing attestation</summary>
    public required string BankCode { get; set; }
    
    /// <summary>Bank name</summary>
    public required string BankName { get; set; }
    
    /// <summary>Attestation statement from bank</summary>
    public string? Statement { get; set; }
    
    /// <summary>Attestation status: PENDING, CONFIRMED, REFUSED, SILENT, EXPIRED</summary>
    public PostingAttestationStatus Status { get; set; } = PostingAttestationStatus.PENDING;
    
    /// <summary>Issuer type: SYSTEM or OFFICER</summary>
    public required string IssuerType { get; set; }
    
    /// <summary>Issuer identifier (system ID or officer ID)</summary>
    public string? IssuerId { get; set; }
    
    /// <summary>Issuer name if officer</summary>
    public string? IssuerName { get; set; }
    
    /// <summary>Optional digital signature from bank</summary>
    public string? BankSignature { get; set; }
    
    /// <summary>Attestation request sent timestamp</summary>
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Attestation response received timestamp</summary>
    public DateTime? RespondedAt { get; set; }
    
    /// <summary>SLA deadline for attestation response</summary>
    public DateTime SlaDeadline { get; set; }
    
    /// <summary>Was attestation received within SLA</summary>
    public bool WithinSla { get; set; } = true;
    
    /// <summary>Number of reminder requests sent</summary>
    public int ReminderCount { get; set; }
    
    /// <summary>Last reminder sent timestamp</summary>
    public DateTime? LastReminderAt { get; set; }
    
    /// <summary>Has this attestation triggered escalation</summary>
    public bool HasTriggeredEscalation { get; set; }
    
    /// <summary>Escalation triggered timestamp</summary>
    public DateTime? EscalationTriggeredAt { get; set; }
    
    /// <summary>LICK signature for attestation record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of attestation record</summary>
    public string? RecordHash { get; set; }
    
    /// <summary>Raw response from bank (JSON)</summary>
    public string? RawResponseJson { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}

/// <summary>
/// Phase 7: Spendability Assertion Test
/// Automatically tests if funds are actually spendable through various methods.
/// </summary>
public class SpendabilityTest
{
    public Guid Id { get; set; } = SecureGuidGenerator.Create();
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Type of spendability test</summary>
    public SpendabilityTestType TestType { get; set; }
    
    /// <summary>Test result status</summary>
    public SpendabilityTestResult Result { get; set; } = SpendabilityTestResult.PENDING;
    
    /// <summary>Test amount in minor units (for micro-debit tests)</summary>
    public long? TestAmountMinorUnits { get; set; }
    
    /// <summary>Test currency</summary>
    public string? TestCurrency { get; set; }
    
    /// <summary>Test initiated timestamp</summary>
    public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Test completed timestamp</summary>
    public DateTime? CompletedAt { get; set; }
    
    /// <summary>Test timeout deadline</summary>
    public DateTime TimeoutDeadline { get; set; }
    
    /// <summary>Test reference ID (for tracking)</summary>
    public string? TestReferenceId { get; set; }
    
    /// <summary>Failure reason if test failed</summary>
    public string? FailureReason { get; set; }
    
    /// <summary>Failure code from bank/system</summary>
    public string? FailureCode { get; set; }
    
    /// <summary>Has this test triggered SPENDABILITY_WITHHELD_EXCEPTION</summary>
    public bool HasTriggeredViolation { get; set; }
    
    /// <summary>Violation triggered timestamp</summary>
    public DateTime? ViolationTriggeredAt { get; set; }
    
    /// <summary>Raw test response (JSON)</summary>
    public string? RawResponseJson { get; set; }
    
    /// <summary>LICK signature for test record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of test record</summary>
    public string? RecordHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}

/// <summary>
/// Phase 5: Bank Narrative Lock
/// Captures and locks the first explanation from a bank to prevent story-swapping.
/// </summary>
public class NarrativeLock
{
    public Guid Id { get; set; } = SecureGuidGenerator.Create();
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Bank providing the narrative</summary>
    public required string BankCode { get; set; }
    
    /// <summary>Narrative sequence number (1 = first/locked narrative)</summary>
    public int SequenceNumber { get; set; }
    
    /// <summary>The narrative text from bank</summary>
    public required string NarrativeText { get; set; }
    
    /// <summary>SHA256 hash of narrative text (immutable)</summary>
    public required string NarrativeHash { get; set; }
    
    /// <summary>Narrative lock status</summary>
    public NarrativeLockStatus Status { get; set; } = NarrativeLockStatus.AWAITING;
    
    /// <summary>Is this the first/locked narrative</summary>
    public bool IsFirstNarrative { get; set; }
    
    /// <summary>Reference to prior narrative hash (for subsequent narratives)</summary>
    public string? PriorNarrativeHash { get; set; }
    
    /// <summary>Delta explanation (for subsequent narratives)</summary>
    public string? DeltaExplanation { get; set; }
    
    /// <summary>Has drift been detected from first narrative</summary>
    public bool DriftDetected { get; set; }
    
    /// <summary>Drift score (0-100, higher = more drift)</summary>
    public int? DriftScore { get; set; }
    
    /// <summary>Has CREDIBILITY_BREACH_EVENT been triggered</summary>
    public bool CredibilityBreachTriggered { get; set; }
    
    /// <summary>Credibility breach timestamp</summary>
    public DateTime? CredibilityBreachAt { get; set; }
    
    /// <summary>Source of narrative (EMAIL, API, PHONE, LETTER)</summary>
    public required string NarrativeSource { get; set; }
    
    /// <summary>Person/system providing narrative</summary>
    public string? NarrativeProvider { get; set; }
    
    /// <summary>Narrative received timestamp</summary>
    public DateTime ReceivedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>LICK signature for narrative record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}
