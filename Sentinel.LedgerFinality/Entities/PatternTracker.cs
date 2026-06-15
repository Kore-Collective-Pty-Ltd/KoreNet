using System.Security.Cryptography;
using Sentinel.LedgerFinality.Enums;

namespace Sentinel.LedgerFinality.Entities;

/// <summary>
/// Phase 8: Cross-Bank Pattern Correlation
/// Tracks patterns across banks, corridors, account types, and delay patterns.
/// </summary>
public class PatternTracker
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    /// <summary>Pattern type being tracked</summary>
    public PatternType PatternType { get; set; }
    
    /// <summary>Pattern code for categorization</summary>
    public required string PatternCode { get; set; }
    
    /// <summary>Human-readable pattern description</summary>
    public required string Description { get; set; }
    
    /// <summary>Bank code (if bank-specific pattern)</summary>
    public string? BankCode { get; set; }
    
    /// <summary>Bank name</summary>
    public string? BankName { get; set; }
    
    /// <summary>Corridor (if corridor-specific pattern)</summary>
    public string? Corridor { get; set; }
    
    /// <summary>Account type (TRUST, TREASURY, IOLTA, SOVEREIGN, STANDARD)</summary>
    public string? AccountType { get; set; }
    
    /// <summary>Currency (if currency-specific pattern)</summary>
    public string? Currency { get; set; }
    
    /// <summary>Amount threshold (if amount-specific pattern)</summary>
    public long? AmountThresholdMinorUnits { get; set; }
    
    /// <summary>Time of day range start (if time-specific pattern)</summary>
    public TimeSpan? TimeOfDayStart { get; set; }
    
    /// <summary>Time of day range end</summary>
    public TimeSpan? TimeOfDayEnd { get; set; }
    
    /// <summary>Number of occurrences detected</summary>
    public int OccurrenceCount { get; set; }
    
    /// <summary>First occurrence timestamp</summary>
    public DateTime FirstOccurrenceAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Last occurrence timestamp</summary>
    public DateTime LastOccurrenceAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Average delay in minutes (for delay patterns)</summary>
    public double? AverageDelayMinutes { get; set; }
    
    /// <summary>Maximum delay in minutes</summary>
    public double? MaxDelayMinutes { get; set; }
    
    /// <summary>Minimum delay in minutes</summary>
    public double? MinDelayMinutes { get; set; }
    
    /// <summary>Pattern confidence score (0-100)</summary>
    public int ConfidenceScore { get; set; }
    
    /// <summary>Has this pattern been exposed to regulators</summary>
    public bool IsExposed { get; set; }
    
    /// <summary>Exposure timestamp</summary>
    public DateTime? ExposedAt { get; set; }
    
    /// <summary>Regulator bundle ID if exposed</summary>
    public Guid? RegulatorBundleId { get; set; }
    
    /// <summary>Risk weight assigned to this pattern (1-10)</summary>
    public int RiskWeight { get; set; }
    
    /// <summary>Has this pattern triggered counterparty risk elevation</summary>
    public bool HasElevatedRisk { get; set; }
    
    /// <summary>Risk elevation timestamp</summary>
    public DateTime? RiskElevatedAt { get; set; }
    
    /// <summary>Transaction IDs contributing to this pattern (JSON array)</summary>
    public string? ContributingTransactionIdsJson { get; set; }
    
    /// <summary>Pattern analysis data (JSON)</summary>
    public string? AnalysisDataJson { get; set; }
    
    /// <summary>LICK signature for pattern record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of pattern record</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Is this pattern active</summary>
    public bool IsActive { get; set; } = true;
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Phase 8: Pattern Exposure Report
/// Generated report exposing systemic behavior patterns.
/// </summary>
public class PatternExposureReport
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    /// <summary>Report reference number</summary>
    public required string ReportReference { get; set; }
    
    /// <summary>Report title</summary>
    public required string Title { get; set; }
    
    /// <summary>Report period start</summary>
    public DateTime PeriodStart { get; set; }
    
    /// <summary>Report period end</summary>
    public DateTime PeriodEnd { get; set; }
    
    /// <summary>Target bank code (if bank-specific report)</summary>
    public string? TargetBankCode { get; set; }
    
    /// <summary>Target bank name</summary>
    public string? TargetBankName { get; set; }
    
    /// <summary>Target corridor (if corridor-specific report)</summary>
    public string? TargetCorridor { get; set; }
    
    /// <summary>Number of patterns included</summary>
    public int PatternCount { get; set; }
    
    /// <summary>Total transactions analyzed</summary>
    public int TotalTransactionsAnalyzed { get; set; }
    
    /// <summary>Total violations detected</summary>
    public int TotalViolationsDetected { get; set; }
    
    /// <summary>Overall risk score (0-100)</summary>
    public int OverallRiskScore { get; set; }
    
    /// <summary>Executive summary</summary>
    public required string ExecutiveSummary { get; set; }
    
    /// <summary>Pattern details JSON</summary>
    public string? PatternDetailsJson { get; set; }
    
    /// <summary>Statistical analysis JSON</summary>
    public string? StatisticalAnalysisJson { get; set; }
    
    /// <summary>Recommendations JSON</summary>
    public string? RecommendationsJson { get; set; }
    
    /// <summary>Report generated timestamp</summary>
    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Report PDF content (base64)</summary>
    public string? PdfBase64 { get; set; }
    
    /// <summary>PDF hash for verification</summary>
    public string? PdfHash { get; set; }
    
    /// <summary>Has report been submitted to regulator</summary>
    public bool IsSubmittedToRegulator { get; set; }
    
    /// <summary>Submission timestamp</summary>
    public DateTime? SubmittedAt { get; set; }
    
    /// <summary>Regulator acknowledgement reference</summary>
    public string? RegulatorAckReference { get; set; }
    
    /// <summary>LICK signature for report</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of report</summary>
    public required string ReportHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Phase 3: Hard SLA Clock Entry
/// Tracks irreversible SLA deadlines and consequences.
/// </summary>
public class HardSlaClockEntry
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>SLA tier (T+X, T+Y, T+Z)</summary>
    public required string SlaTier { get; set; }
    
    /// <summary>SLA action type</summary>
    public HardSlaAction ActionType { get; set; }
    
    /// <summary>SLA deadline timestamp (UTC)</summary>
    public DateTime Deadline { get; set; }
    
    /// <summary>Hours from settlement to deadline</summary>
    public int HoursFromSettlement { get; set; }
    
    /// <summary>Has deadline been reached</summary>
    public bool DeadlineReached { get; set; }
    
    /// <summary>Deadline reached timestamp</summary>
    public DateTime? DeadlineReachedAt { get; set; }
    
    /// <summary>Has action been executed</summary>
    public bool ActionExecuted { get; set; }
    
    /// <summary>Action executed timestamp</summary>
    public DateTime? ActionExecutedAt { get; set; }
    
    /// <summary>Action result</summary>
    public string? ActionResult { get; set; }
    
    /// <summary>Is this SLA entry active</summary>
    public bool IsActive { get; set; } = true;
    
    /// <summary>Was this SLA met (transaction progressed before deadline)</summary>
    public bool SlaMet { get; set; }
    
    /// <summary>SLA met timestamp</summary>
    public DateTime? SlaMetAt { get; set; }
    
    /// <summary>Target entity for action (bank, regulator, treasury)</summary>
    public string? TargetEntity { get; set; }
    
    /// <summary>Target contact email</summary>
    public string? TargetContactEmail { get; set; }
    
    /// <summary>Notice content (for PRE_NOTICE actions)</summary>
    public string? NoticeContent { get; set; }
    
    /// <summary>Notice sent timestamp</summary>
    public DateTime? NoticeSentAt { get; set; }
    
    /// <summary>Regulator bundle ID (for REGULATOR_BUNDLE actions)</summary>
    public Guid? RegulatorBundleId { get; set; }
    
    /// <summary>Treasury instruction ID (for TREASURY_RECALL actions)</summary>
    public string? TreasuryInstructionId { get; set; }
    
    /// <summary>LICK signature for SLA entry</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of SLA entry</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Updated timestamp</summary>
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}

/// <summary>
/// Phase 6: Replay Settlement Record
/// Tracks forced reconciliation and replay settlement operations.
/// </summary>
public class ReplaySettlementRecord
{
    public Guid Id { get; set; } = CreateSecureGuid();
    private static Guid CreateSecureGuid() { var b = new byte[16]; RandomNumberGenerator.Fill(b); return new Guid(b); }
    
    public Guid TransactionId { get; set; }
    
    /// <summary>Replay mode</summary>
    public ReplayMode Mode { get; set; }
    
    /// <summary>Replay reference number</summary>
    public required string ReplayReference { get; set; }
    
    /// <summary>Settlement proof (UETR/IMAD/OMAD)</summary>
    public required string SettlementProof { get; set; }
    
    /// <summary>Settlement proof type</summary>
    public required string SettlementProofType { get; set; }
    
    /// <summary>Replay initiated timestamp</summary>
    public DateTime InitiatedAt { get; set; } = DateTime.UtcNow;
    
    /// <summary>Replay completed timestamp</summary>
    public DateTime? CompletedAt { get; set; }
    
    /// <summary>Was replay successful</summary>
    public bool IsSuccessful { get; set; }
    
    /// <summary>Failure reason if not successful</summary>
    public string? FailureReason { get; set; }
    
    /// <summary>Suspense ledger reconciled</summary>
    public bool SuspenseLedgerReconciled { get; set; }
    
    /// <summary>Suspense ledger reconciliation details JSON</summary>
    public string? SuspenseLedgerDetailsJson { get; set; }
    
    /// <summary>Nostro reconciled</summary>
    public bool NostroReconciled { get; set; }
    
    /// <summary>Nostro reconciliation details JSON</summary>
    public string? NostroDetailsJson { get; set; }
    
    /// <summary>Clearing accounts reconciled</summary>
    public bool ClearingAccountsReconciled { get; set; }
    
    /// <summary>Clearing accounts reconciliation details JSON</summary>
    public string? ClearingAccountsDetailsJson { get; set; }
    
    /// <summary>Evidence collected during replay (JSON)</summary>
    public string? EvidenceCollectedJson { get; set; }
    
    /// <summary>Discrepancies found during reconciliation (JSON)</summary>
    public string? DiscrepanciesJson { get; set; }
    
    /// <summary>Reconciliation report generated</summary>
    public bool ReportGenerated { get; set; }
    
    /// <summary>Report PDF content (base64)</summary>
    public string? ReportPdfBase64 { get; set; }
    
    /// <summary>Report hash</summary>
    public string? ReportHash { get; set; }
    
    /// <summary>Initiated by (system or operator)</summary>
    public required string InitiatedBy { get; set; }
    
    /// <summary>LICK signature for replay record</summary>
    public string? LickSignature { get; set; }
    
    /// <summary>SHA256 hash of replay record</summary>
    public required string RecordHash { get; set; }
    
    /// <summary>Created timestamp</summary>
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    
    // Navigation
    public LedgerFinalityTransaction? Transaction { get; set; }
}
