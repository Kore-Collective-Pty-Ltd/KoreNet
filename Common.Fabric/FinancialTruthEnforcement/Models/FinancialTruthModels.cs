// FinancialTruthModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 2: Financial Truth Enforcement
// Invariant: No money exists unless it is survivable, settled, posted, reconciled, and legally owned

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.FinancialTruthEnforcement.Models;

#region Enums

public enum SettlementStatus
{
    Pending,
    InProgress,
    Settled,
    Failed,
    Reversed,
    Disputed
}

public enum PostingStatus
{
    Pending,
    Posted,
    Reversed,
    Failed,
    Suspended
}

public enum ReconciliationStatus
{
    Pending,
    Matched,
    Unmatched,
    PartialMatch,
    Disputed,
    Resolved
}

public enum FinalityStatus
{
    Provisional,
    Conditional,
    Final,
    Irrevocable,
    Disputed
}

public enum LedgerType
{
    GeneralLedger,
    SubLedger,
    ClientLedger,
    NostroLedger,
    VostroLedger,
    SuspenseLedger,
    ControlLedger
}

public enum TransactionType
{
    Credit,
    Debit,
    Transfer,
    Settlement,
    Adjustment,
    Reversal,
    Fee,
    Interest
}

public enum SettlementRail
{
    SWIFT,
    SEPA,
    FEDWIRE,
    CHAPS,
    RTGS,
    ACH,
    PASA,
    Blockchain,
    Internal
}

public enum APOState
{
    Invisible,
    Visible,
    Dependable,
    Available,
    Spendable
}

#endregion

#region Settlement Models

public class SettlementVerification
{
    public string VerificationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string TransactionId { get; set; } = string.Empty;
    public SettlementRail Rail { get; set; }
    public SettlementStatus Status { get; set; }
    public DateTime InitiatedAt { get; set; }
    public DateTime? SettledAt { get; set; }
    public DateTime? VerifiedAt { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string SourceAccount { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string SettlementReference { get; set; } = string.Empty;
    public bool PASARailCrossed { get; set; }
    public DateTime? PASACrossingTime { get; set; }
    public string NodeDeskConfirmation { get; set; } = string.Empty;
    public List<string> VerificationSteps { get; set; } = new();
    public List<SettlementVerificationError> Errors { get; set; } = new();
}

public class SettlementVerificationError
{
    public string ErrorCode { get; set; } = string.Empty;
    public string ErrorMessage { get; set; } = string.Empty;
    public DateTime OccurredAt { get; set; }
    public bool IsRecoverable { get; set; }
}

public class SettlementBatch
{
    public string BatchId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public SettlementRail Rail { get; set; }
    public int TotalTransactions { get; set; }
    public int SettledTransactions { get; set; }
    public int FailedTransactions { get; set; }
    public decimal TotalAmount { get; set; }
    public decimal SettledAmount { get; set; }
    public SettlementStatus Status { get; set; }
    public List<SettlementVerification> Verifications { get; set; } = new();
}

#endregion

#region GL Posting Models

public class GLPosting
{
    public string PostingId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string TransactionId { get; set; } = string.Empty;
    public DateTime PostingDate { get; set; }
    public DateTime ValueDate { get; set; }
    public PostingStatus Status { get; set; }
    public List<GLEntry> Entries { get; set; } = new();
    public bool IsBalanced { get; set; }
    public decimal TotalDebits { get; set; }
    public decimal TotalCredits { get; set; }
    public string PostedBy { get; set; } = string.Empty;
    public DateTime? ReversedAt { get; set; }
    public string ReversalReason { get; set; } = string.Empty;
    public string AuditHash { get; set; } = string.Empty;
}

public class GLEntry
{
    public string EntryId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string AccountCode { get; set; } = string.Empty;
    public string AccountName { get; set; } = string.Empty;
    public LedgerType LedgerType { get; set; }
    public TransactionType TransactionType { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public bool IsDebit { get; set; }
    public string Description { get; set; } = string.Empty;
    public Dictionary<string, string> Dimensions { get; set; } = new();
}

public class GLAccount
{
    public string AccountCode { get; set; } = string.Empty;
    public string AccountName { get; set; } = string.Empty;
    public LedgerType LedgerType { get; set; }
    public string ParentAccountCode { get; set; } = string.Empty;
    public decimal Balance { get; set; }
    public string Currency { get; set; } = "USD";
    public bool IsActive { get; set; }
    public DateTime CreatedAt { get; set; }
    public DateTime LastPostingAt { get; set; }
}

#endregion

#region Sub-Ledger Models

public class SubLedgerPosting
{
    public string PostingId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string TransactionId { get; set; } = string.Empty;
    public string SubLedgerId { get; set; } = string.Empty;
    public string SubLedgerType { get; set; } = string.Empty;
    public DateTime PostingDate { get; set; }
    public DateTime ValueDate { get; set; }
    public PostingStatus Status { get; set; }
    public List<SubLedgerEntry> Entries { get; set; } = new();
    public bool IsReconciled { get; set; }
    public string GLPostingId { get; set; } = string.Empty;
}

public class SubLedgerEntry
{
    public string EntryId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string EntityId { get; set; } = string.Empty;
    public string EntityType { get; set; } = string.Empty;
    public TransactionType TransactionType { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public bool IsDebit { get; set; }
    public string Description { get; set; } = string.Empty;
    public Dictionary<string, object> Metadata { get; set; } = new();
}

public class SubLedger
{
    public string SubLedgerId { get; set; } = string.Empty;
    public string SubLedgerName { get; set; } = string.Empty;
    public string SubLedgerType { get; set; } = string.Empty;
    public string ControlAccountCode { get; set; } = string.Empty;
    public decimal TotalBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public int EntityCount { get; set; }
    public DateTime LastReconciliation { get; set; }
    public bool IsReconciled { get; set; }
}

#endregion

#region Reconciliation Models

public class ReconciliationResult
{
    public string ReconciliationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime ReconciliationDate { get; set; } = DateTime.UtcNow;
    public string ReconciliationType { get; set; } = string.Empty;
    public ReconciliationStatus Status { get; set; }
    public decimal ExpectedBalance { get; set; }
    public decimal ActualBalance { get; set; }
    public decimal Difference { get; set; }
    public int TotalItems { get; set; }
    public int MatchedItems { get; set; }
    public int UnmatchedItems { get; set; }
    public List<ReconciliationBreak> Breaks { get; set; } = new();
    public TimeSpan Duration { get; set; }
    public string PerformedBy { get; set; } = string.Empty;
}

public class ReconciliationBreak
{
    public string BreakId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string BreakType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string SourceReference { get; set; } = string.Empty;
    public string TargetReference { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; }
    public bool IsResolved { get; set; }
    public DateTime? ResolvedAt { get; set; }
    public string Resolution { get; set; } = string.Empty;
}

public class ReconciliationRule
{
    public string RuleId { get; set; } = string.Empty;
    public string RuleName { get; set; } = string.Empty;
    public string SourceLedger { get; set; } = string.Empty;
    public string TargetLedger { get; set; } = string.Empty;
    public string MatchingCriteria { get; set; } = string.Empty;
    public decimal Tolerance { get; set; }
    public bool IsActive { get; set; }
    public int Priority { get; set; }
}

#endregion

#region Economic Finality Models

public class EconomicFinalityGate
{
    public string GateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string TransactionId { get; set; } = string.Empty;
    public FinalityStatus Status { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? FinalizedAt { get; set; }
    public List<FinalityCondition> Conditions { get; set; } = new();
    public bool AllConditionsMet { get; set; }
    public string FinalityProof { get; set; } = string.Empty;
    public string BlockchainAnchor { get; set; } = string.Empty;
}

public class FinalityCondition
{
    public string ConditionId { get; set; } = string.Empty;
    public string ConditionType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public bool IsMet { get; set; }
    public DateTime? MetAt { get; set; }
    public string Evidence { get; set; } = string.Empty;
}

public class FinalityProof
{
    public string ProofId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string TransactionId { get; set; } = string.Empty;
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    public string ProofType { get; set; } = string.Empty;
    public string ProofHash { get; set; } = string.Empty;
    public string MerkleRoot { get; set; } = string.Empty;
    public string BlockchainTxHash { get; set; } = string.Empty;
    public int BlockNumber { get; set; }
    public int Confirmations { get; set; }
    public bool IsIrrevocable { get; set; }
}

#endregion

#region APO State Models

public class APOStateTransition
{
    public string TransitionId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string TransactionId { get; set; } = string.Empty;
    public string Uetr { get; set; } = string.Empty;
    public string UetrFormatted { get; set; } = string.Empty;
    public string Uip { get; set; } = string.Empty;
    public bool UipVisible { get; set; }
    public bool UetrOpenToReceiver { get; set; }
    public APOState FromState { get; set; }
    public APOState ToState { get; set; }
    public DateTime TransitionedAt { get; set; } = DateTime.UtcNow;
    public string Reason { get; set; } = string.Empty;
    public bool PASARailVerified { get; set; }
    public string NodeDeskConfirmation { get; set; } = string.Empty;
    public List<string> Prerequisites { get; set; } = new();
    public bool AllPrerequisitesMet { get; set; }
}

public class APOStateRequirements
{
    public APOState State { get; set; }
    public List<string> RequiredConditions { get; set; } = new();
    public bool RequiresPASARailCrossing { get; set; }
    public bool AcceptsSwiftGpiConfirmation { get; set; }
    public bool RequiresNodeDeskConfirmation { get; set; }
    public bool RequiresSettlementVerification { get; set; }
    public bool RequiresGLPosting { get; set; }
    public bool RequiresReconciliation { get; set; }
    public TimeSpan MinimumHoldTime { get; set; }
}

#endregion

#region Financial Truth State

public class FinancialTruthState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public string Version { get; set; } = "7.7.7";
    public DateTime AssessmentTimestamp { get; set; } = DateTime.UtcNow;
    
    public SettlementTruthStatus SettlementTruth { get; set; } = new();
    public PostingTruthStatus PostingTruth { get; set; } = new();
    public ReconciliationTruthStatus ReconciliationTruth { get; set; } = new();
    public FinalityTruthStatus FinalityTruth { get; set; } = new();
    
    public decimal OverallTruthScore { get; set; }
    public bool AllInvariantsMet { get; set; }
    public List<TruthViolation> Violations { get; set; } = new();
}

public class SettlementTruthStatus
{
    public long TotalTransactions { get; set; }
    public long SettledTransactions { get; set; }
    public long PendingTransactions { get; set; }
    public long FailedTransactions { get; set; }
    public decimal SettlementRate { get; set; }
    public TimeSpan AverageSettlementTime { get; set; }
    public decimal TotalSettledAmount { get; set; }
    public decimal TotalPendingAmount { get; set; }
    public bool AllSettlementsVerified { get; set; }
}

public class PostingTruthStatus
{
    public long TotalPostings { get; set; }
    public long BalancedPostings { get; set; }
    public long UnbalancedPostings { get; set; }
    public decimal PostingAccuracy { get; set; }
    public bool GLSubLedgerReconciled { get; set; }
    public decimal GLBalance { get; set; }
    public decimal SubLedgerBalance { get; set; }
    public decimal Variance { get; set; }
}

public class ReconciliationTruthStatus
{
    public long TotalReconciliations { get; set; }
    public long SuccessfulReconciliations { get; set; }
    public long FailedReconciliations { get; set; }
    public decimal ReconciliationRate { get; set; }
    public int OpenBreaks { get; set; }
    public decimal OpenBreakAmount { get; set; }
    public DateTime LastFullReconciliation { get; set; }
    public TimeSpan AverageReconciliationTime { get; set; }
}

public class FinalityTruthStatus
{
    public long TotalTransactions { get; set; }
    public long FinalizedTransactions { get; set; }
    public long PendingFinalization { get; set; }
    public decimal FinalizationRate { get; set; }
    public TimeSpan AverageFinalityTime { get; set; }
    public long BlockchainAnchored { get; set; }
    public bool AllFinalityGatesPassed { get; set; }
}

public class TruthViolation
{
    public string ViolationId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string ViolationType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string AffectedEntity { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime DetectedAt { get; set; }
    public string Severity { get; set; } = string.Empty;
    public bool IsResolved { get; set; }
    public string Resolution { get; set; } = string.Empty;
}

#endregion
