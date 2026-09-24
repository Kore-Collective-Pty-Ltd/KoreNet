using System.Security.Cryptography;
using Sentinel.LedgerFinality.Enums;

namespace Sentinel.LedgerFinality.Entities;

/// <summary>
/// Core entity tracking ledger finality state for a transaction.
/// Implements the canonical state machine: INITIATED → ACKNOWLEDGED → SETTLED → POSTED → AVAILABLE → SPENDABLE
/// </summary>
public class LedgerFinalityTransaction
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    /// <summary>KoreID for the transaction</summary>
    public required string KoreId { get; set; }
    
    /// <summary>SWIFT UETR (Unique End-to-End Transaction Reference)</summary>
    public string? Uetr { get; set; }
    
    /// <summary>Fedwire IMAD (Input Message Accountability Data)</summary>
    public string? Imad { get; set; }
    
    /// <summary>Fedwire OMAD (Output Message Accountability Data)</summary>
    public string? Omad { get; set; }
    
    /// <summary>Current ledger state</summary>
    public LedgerState CurrentState { get; set; } = LedgerState.INITIATED;
    
    /// <summary>Previous ledger state (for audit)</summary>
    public LedgerState? PreviousState { get; set; }
    
    /// <summary>State version for optimistic concurrency</summary>
    public int StateVersion { get; set; } = 1;
    
    /// <summary>Transaction amount in minor units</summary>
    public long AmountMinorUnits { get; set; }
    
    /// <summary>Currency code (ISO 4217)</summary>
    public required string Currency { get; set; }
    
    /// <summary>Sending bank BIC/SWIFT code</summary>
    public required string SenderBankCode { get; set; }
    
    /// <summary>Receiving bank BIC/SWIFT code</summary>
    public required string ReceiverBankCode { get; set; }
    
    /// <summary>Payment corridor (e.g., US-ZA, EU-UK)</summary>
    public required string Corridor { get; set; }
    
    /// <summary>Account type (TRUST, TREASURY, IOLTA, SOVEREIGN, STANDARD)</summary>
    public required string AccountType { get; set; }
    
    /// <summary>Payment rail type (SWIFT, FEDWIRE, SEPA, RTGS, etc.)</summary>
    public required string RailType { get; set; }
    
    /// <summary>Transaction initiated timestamp (UTC)</summary>
    public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Transaction acknowledged timestamp (UTC)</summary>
    public DateTime? AcknowledgedAt { get; set; }
    
    /// <summary>Transaction settled timestamp (UTC)</summary>
    public DateTime? SettledAt { get; set; }
    
    /// <summary>Transaction posted timestamp (UTC)</summary>
    public DateTime? PostedAt { get; set; }
    
    /// <summary>Transaction available timestamp (UTC)</summary>
    public DateTime? AvailableAt { get; set; }
    
    /// <summary>Transaction spendable timestamp (UTC)</summary>
    public DateTime? SpendableAt { get; set; }
    
    /// <summary>Is transaction in violation state</summary>
    public bool IsInViolation { get; set; }
    
    /// <summary>Current violation type if any</summary>
    public LedgerViolationType? ViolationType { get; set; }
    
    /// <summary>Violation detected timestamp</summary>
    public DateTime? ViolationDetectedAt { get; set; }
    
    /// <summary>Is transaction frozen</summary>
    public bool IsFrozen { get; set; }
    
    /// <summary>Freeze reason if frozen</summary>
    public string? FreezeReason { get; set; }
    
    /// <summary>Current escalation tier (0-5)</summary>
    public int EscalationTier { get; set; }
    
    /// <summary>LICK signature for current state</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>LICK signature timestamp</summary>
    public DateTime? LickSignedAt { get; set; }
    
    /// <summary>Hash of all state transitions for integrity</summary>
    public string? StateChainHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Last updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation properties
    public ICollection<LedgerStateTransition> StateTransitions { get; set; } = new List<LedgerStateTransition>();
    public ICollection<PostingAttestation> PostingAttestations { get; set; } = new List<PostingAttestation>();
    public ICollection<SpendabilityTest> SpendabilityTests { get; set; } = new List<SpendabilityTest>();
    public ICollection<NarrativeLock> NarrativeLocks { get; set; } = new List<NarrativeLock>();
    public ICollection<LedgerViolationEvent> ViolationEvents { get; set; } = new List<LedgerViolationEvent>();
    public ICollection<RegulatorBundle> RegulatorBundles { get; set; } = new List<RegulatorBundle>();
    public ICollection<SentinelAutoActionLog> AutoActionLogs { get; set; } = new List<SentinelAutoActionLog>();
}

/// <summary>
/// Records each state transition with full audit trail.
/// </summary>
public class LedgerStateTransition
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>State before transition</summary>
    public LedgerState FromState { get; set; }
    
    /// <summary>State after transition</summary>
    public LedgerState ToState { get; set; }
    
    /// <summary>Transition timestamp (UTC)</summary>
    public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Evidence that triggered this transition</summary>
    public string? TriggerEvidence { get; set; }
    
    /// <summary>Evidence type (BANK_ACK, SWIFT_GPI, MT910, etc.)</summary>
    public string? EvidenceType { get; set; }
    
    /// <summary>LICK signature for this transition</summary>
    public required string LickSignature { get; set; }
    
    /// <summary>KoreID for audit</summary>
    public required string KoreId { get; set; }
    
    /// <summary>UETR/IMAD/OMAD reference</summary>
    public string? TransactionReference { get; set; }
    
    /// <summary>SHA256 hash of transition record</summary>
    public required string TransitionHash { get; set; }
    
    /// <summary>Previous transition hash (chain)</summary>
    public string? PreviousTransitionHash { get; set; }
    
    /// <summary>SLA deadline for next transition</summary>
    public DateTime? NextTransitionSlaDeadline { get; set; }
    
    /// <summary>Was this transition within SLA</summary>
    public bool WithinSla { get; set; } = true;
    
    /// <summary>Transition metadata JSON</summary>
    public string? MetadataJson { get; set; }
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}
