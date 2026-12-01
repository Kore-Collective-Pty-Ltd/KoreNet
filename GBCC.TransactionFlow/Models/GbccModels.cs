using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;
using GBCC.TransactionFlow.Enums;

namespace GBCC.TransactionFlow.Models;

/// <summary>
/// Core transaction flowing through the GBCC 7-layer pipeline.
/// Carries state from L1 ingestion through L7 regulatory compliance.
/// </summary>
public class GbccTransaction
{
    [Required]
    public string TransactionId { get; set; } = string.Empty;

    [Required]
    public string KoreId { get; set; } = string.Empty;

    public string Uetr { get; set; } = string.Empty;

    public string Pid { get; set; } = string.Empty;

    public string Ssi { get; set; } = string.Empty;

    public string VaultId { get; set; } = string.Empty;

    public string EscrowAddress { get; set; } = string.Empty;

    public string UllRid { get; set; } = string.Empty;

    public TransactionState CurrentState { get; set; } = TransactionState.INIT;

    public TransactionState PreviousState { get; set; } = TransactionState.INIT;

    public decimal Amount { get; set; }

    public string Currency { get; set; } = string.Empty;

    public string SenderBankCode { get; set; } = string.Empty;

    public string SenderBankBic { get; set; } = string.Empty;

    public string SenderAccountNumber { get; set; } = string.Empty;

    public string SenderAccountName { get; set; } = string.Empty;

    public string ReceiverBankCode { get; set; } = string.Empty;

    public string ReceiverBankBic { get; set; } = string.Empty;

    public string ReceiverAccountNumber { get; set; } = string.Empty;

    public string ReceiverAccountName { get; set; } = string.Empty;

    public string Corridor { get; set; } = string.Empty;

    public string RailType { get; set; } = string.Empty;

    /// <summary>L3 - Intelligence outcome from SniffSniff AI.</summary>
    public IntelligenceOutcome IntelligenceOutcome { get; set; } = IntelligenceOutcome.OK;

    public string IntelligenceNotes { get; set; } = string.Empty;

    /// <summary>L4 - Bank reconciliation status.</summary>
    public BankConfirmationStatus BankStatus { get; set; } = BankConfirmationStatus.NOT_CHECKED;

    public string BankReference { get; set; } = string.Empty;

    /// <summary>L5 - Current ledger assignment.</summary>
    public LedgerType LedgerAssignment { get; set; } = LedgerType.RECOGNITION;

    public PromotionDecision PromotionDecision { get; set; } = PromotionDecision.PENDING;

    public string PromotionReason { get; set; } = string.Empty;

    /// <summary>L6 - Audit hash chain.</summary>
    public string AuditHash { get; set; } = string.Empty;

    public string PreviousAuditHash { get; set; } = string.Empty;

    public string LickSignature { get; set; } = string.Empty;

    /// <summary>L7 - Regulatory compliance status.</summary>
    public bool IsRegulatoryCompliant { get; set; }

    public List<string> ApplicableFrameworks { get; set; } = new();

    public List<string> ComplianceNotes { get; set; } = new();

    /// <summary>GBCC Authority fields.</summary>
    public GbccRiskClass GbccRiskClass { get; set; } = GbccRiskClass.MEDIUM;

    public int GbccSlaBreach { get; set; }

    public DateTime? GbccEscalationDeadline { get; set; }

    public GbccEscalationAction? GbccCurrentAction { get; set; }

    /// <summary>Timestamps.</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public DateTime? ReceivedAt { get; set; }

    public DateTime? DocumentedAt { get; set; }

    public DateTime? RecognitionCandidateAt { get; set; }

    public DateTime? BankConfirmedAt { get; set; }

    public DateTime? PromotedAt { get; set; }

    public DateTime? SettledAt { get; set; }

    /// <summary>State transition history.</summary>
    public List<GbccStateTransition> StateTransitions { get; set; } = new();

    /// <summary>Audit trail entries.</summary>
    public List<GbccAuditEntry> AuditEntries { get; set; } = new();

    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// L2 - Records each state transition in the orchestration pipeline.
/// </summary>
public class GbccStateTransition
{
    public string TransitionId { get; set; } = string.Empty;

    public string TransactionId { get; set; } = string.Empty;

    public TransactionState FromState { get; set; }

    public TransactionState ToState { get; set; }

    public string Trigger { get; set; } = string.Empty;

    public string Evidence { get; set; } = string.Empty;

    public string TransitionHash { get; set; } = string.Empty;

    public string PreviousTransitionHash { get; set; } = string.Empty;

    public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;

    public string TransitionedBy { get; set; } = string.Empty;
}

/// <summary>
/// L6 - Immutable audit entry for forensic trail.
/// </summary>
public class GbccAuditEntry
{
    public string AuditId { get; set; } = string.Empty;

    public string TransactionId { get; set; } = string.Empty;

    public string Layer { get; set; } = string.Empty;

    public string Action { get; set; } = string.Empty;

    public AuditSeverity Severity { get; set; } = AuditSeverity.INFO;

    public string Details { get; set; } = string.Empty;

    public string ActorId { get; set; } = string.Empty;

    public string RecordHash { get; set; } = string.Empty;

    public string PreviousRecordHash { get; set; } = string.Empty;

    public string LickSignature { get; set; } = string.Empty;

    public DateTime Timestamp { get; set; } = DateTime.UtcNow;

    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// L5 - Recognition ledger entry (pending economic value).
/// Dr: Pending Economic Value / Cr: External Claim Suspense
/// </summary>
public class RecognitionLedgerEntry
{
    [Required]
    public string EntryId { get; set; } = string.Empty;

    [Required]
    public string TransactionId { get; set; } = string.Empty;

    public string DebitAccount { get; set; } = "PENDING_ECONOMIC_VALUE";

    public string CreditAccount { get; set; } = "EXTERNAL_CLAIM_SUSPENSE";

    public decimal Amount { get; set; }

    public string Currency { get; set; } = string.Empty;

    public string EntryHash { get; set; } = string.Empty;

    public string LickSignature { get; set; } = string.Empty;

    public bool IsImmutable { get; set; } = true;

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// L5 - Settlement ledger entry (promoted and confirmed).
/// </summary>
public class SettlementLedgerEntry
{
    [Required]
    public string EntryId { get; set; } = string.Empty;

    [Required]
    public string TransactionId { get; set; } = string.Empty;

    public string SourceRecognitionEntryId { get; set; } = string.Empty;

    public string DebitAccount { get; set; } = string.Empty;

    public string CreditAccount { get; set; } = string.Empty;

    public decimal Amount { get; set; }

    public string Currency { get; set; } = string.Empty;

    public string BankConfirmationRef { get; set; } = string.Empty;

    public string EntryHash { get; set; } = string.Empty;

    public string LickSignature { get; set; } = string.Empty;

    public bool IsImmutable { get; set; } = true;

    public DateTime PromotedAt { get; set; } = DateTime.UtcNow;

    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// GBCC per-bank automation configuration.
/// </summary>
public class GbccBankProfile
{
    [Required]
    public string BankCode { get; set; } = string.Empty;

    public string BankName { get; set; } = string.Empty;

    public string Country { get; set; } = string.Empty;

    public GbccRiskClass RiskClass { get; set; }

    public int SlaPostingMaxHours { get; set; }

    public bool EarlyEscalationEnabled { get; set; }

    public List<GbccEscalationStep> EscalationSteps { get; set; } = new();

    public string DiversionEmphasis { get; set; } = string.Empty;

    public string DefaultAction { get; set; } = string.Empty;

    public string RegulatorCode { get; set; } = string.Empty;
}

/// <summary>
/// Timed escalation step for GBCC per-bank enforcement.
/// </summary>
public class GbccEscalationStep
{
    public int TriggerHours { get; set; }

    public GbccEscalationAction Action { get; set; }

    public string Description { get; set; } = string.Empty;
}

/// <summary>
/// L7 - Regulatory compliance check result.
/// </summary>
public class RegulatoryComplianceResult
{
    public string CheckId { get; set; } = string.Empty;

    public string TransactionId { get; set; } = string.Empty;

    public RegulatoryFramework Framework { get; set; }

    public bool IsCompliant { get; set; }

    public string RuleName { get; set; } = string.Empty;

    public string RuleDescription { get; set; } = string.Empty;

    public List<string> Violations { get; set; } = new();

    public List<string> Warnings { get; set; } = new();

    public DateTime CheckedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Dashboard summary for the KoreNet Live Dashboard.
/// </summary>
public class GbccDashboardSummary
{
    public int TotalTransactions { get; set; }

    public int RecognitionLedgerCount { get; set; }

    public int RecognitionLedgerPending { get; set; }

    public int SettlementLedgerCount { get; set; }

    public int FlaggedCount { get; set; }

    public int BankPendingCount { get; set; }

    public int BankConfirmedCount { get; set; }

    public int PromotedCount { get; set; }

    public int HoldCount { get; set; }

    public int RejectedCount { get; set; }

    public List<GbccTransactionSummary> RecentTransactions { get; set; } = new();

    public List<GbccTransactionSummary> FlaggedTransactions { get; set; } = new();

    public List<GbccTransactionSummary> PendingTransactions { get; set; } = new();

    /// <summary>
    /// W6 settlement-truth reporting: whether the canonical payment-truth
    /// store (KORENET_PAYMENT_TRUTH_STORE_DIR / PaymentTruth:StoreDirectory)
    /// resolved for this read. False = fail-closed UNVERIFIED posture.
    /// </summary>
    public bool SettlementTruthStoreAvailable { get; set; }

    /// <summary>
    /// Settlement-ledger entries backed by a canonical RailSettlement or
    /// DestinationPosting evidence fact. Internal promotion alone never
    /// counts; beneficiary credit is reported separately and is never minted.
    /// </summary>
    public int SettlementLedgerCanonicalEvidenceCount { get; set; }

    /// <summary>Settlement-ledger entries with a recorded BeneficiaryCredit fact (expected: none — no authenticated channel exists).</summary>
    public int SettlementLedgerBeneficiaryCreditCount { get; set; }

    /// <summary>Honesty note describing what the settlement-ledger counts do and do not prove.</summary>
    public string SettlementTruthNote { get; set; } = string.Empty;

    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Lightweight transaction summary for dashboard display.
/// </summary>
public class GbccTransactionSummary
{
    public string TransactionId { get; set; } = string.Empty;

    public TransactionState CurrentState { get; set; }

    public IntelligenceOutcome IntelligenceOutcome { get; set; }

    public BankConfirmationStatus BankStatus { get; set; }

    public LedgerType LedgerAssignment { get; set; }

    public PromotionDecision PromotionDecision { get; set; }

    public decimal Amount { get; set; }

    public string Currency { get; set; } = string.Empty;

    public string Flags { get; set; } = string.Empty;

    /// <summary>
    /// W6 settlement-truth reporting: highest canonical evidence class
    /// recorded for this payment (TRANSPORT_ACK / RAIL_SETTLEMENT /
    /// DESTINATION_POSTING / BENEFICIARY_CREDIT / END_TO_END),
    /// PENDING_EVIDENCE when nothing is recorded, or UNVERIFIED when the
    /// transaction claims an internal settled state without canonical
    /// evidence. Internal ledger state is never promoted to beneficiary
    /// credit or end-to-end completion.
    /// </summary>
    public string CanonicalEvidenceClass { get; set; } = string.Empty;

    public DateTime CreatedAt { get; set; }

    public DateTime UpdatedAt { get; set; }
}

/// <summary>
/// Request to ingest a new transaction into the GBCC pipeline.
/// </summary>
public class IngestTransactionRequest
{
    [Required]
    public string TransactionId { get; set; } = string.Empty;

    public string KoreId { get; set; } = string.Empty;

    public string Uetr { get; set; } = string.Empty;

    public string Pid { get; set; } = string.Empty;

    public string Ssi { get; set; } = string.Empty;

    public string VaultId { get; set; } = string.Empty;

    public string EscrowAddress { get; set; } = string.Empty;

    public string UllRid { get; set; } = string.Empty;

    public decimal Amount { get; set; }

    public string Currency { get; set; } = string.Empty;

    public string SenderBankCode { get; set; } = string.Empty;

    public string SenderBankBic { get; set; } = string.Empty;

    public string SenderAccountNumber { get; set; } = string.Empty;

    public string SenderAccountName { get; set; } = string.Empty;

    public string ReceiverBankCode { get; set; } = string.Empty;

    public string ReceiverBankBic { get; set; } = string.Empty;

    public string ReceiverAccountNumber { get; set; } = string.Empty;

    public string ReceiverAccountName { get; set; } = string.Empty;

    public string Corridor { get; set; } = string.Empty;

    public string RailType { get; set; } = string.Empty;

    public string MessageType { get; set; } = string.Empty;

    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// Result of a GBCC pipeline processing step.
/// </summary>
public class GbccPipelineResult
{
    public bool Success { get; set; }

    public string TransactionId { get; set; } = string.Empty;

    public TransactionState CurrentState { get; set; }

    public string Layer { get; set; } = string.Empty;

    public string Message { get; set; } = string.Empty;

    public string? ErrorCode { get; set; }

    public string? ErrorMessage { get; set; }

    public DateTime ProcessedAt { get; set; } = DateTime.UtcNow;

    public Dictionary<string, string> Details { get; set; } = new();
}
