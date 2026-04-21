namespace KoreOrchestrator.Module.Models;

/// <summary>
/// Request to honour all payments subject to nostro reconciliation.
/// Corrects all historical payments to date and produces a unified view.
/// </summary>
public class HonourAllPaymentsRequest
{
    /// <summary>Bank identifier — if null, processes all banks</summary>
    public string? BankId { get; set; }

    /// <summary>Currency filter — if null, processes all currencies</summary>
    public string? Currency { get; set; }

    /// <summary>LICK HMAC signature for authentication</summary>
    public string LickSignature { get; set; } = string.Empty;

    /// <summary>Include historical payments for correction (default true)</summary>
    public bool CorrectHistorical { get; set; } = true;

    /// <summary>Cutoff date for historical correction — if null, corrects all payments to date</summary>
    public DateTime? HistoricalCutoff { get; set; }

    /// <summary>Settlement rail preference (SWIFT, Fedwire, SEPA, Blockchain, or Auto)</summary>
    public string SettlementRail { get; set; } = "Auto";

    /// <summary>Dry run — reconcile and report without executing settlement</summary>
    public bool DryRun { get; set; } = false;
}

/// <summary>
/// Result of the honour-all-payments orchestration run.
/// </summary>
public class HonourAllPaymentsResult
{
    public bool Success { get; set; }
    public string RunId { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime StartedAt { get; set; }
    public DateTime CompletedAt { get; set; }
    public TimeSpan Duration { get; set; }

    // Reconciliation summary
    public int TotalPaymentsProcessed { get; set; }
    public int PaymentsReconciled { get; set; }
    public int PaymentsSettled { get; set; }
    public int PaymentsCorrected { get; set; }
    public int PaymentsFailed { get; set; }
    public int PaymentsSkipped { get; set; }

    // Nostro recon summary
    public int NostroAccountsReconciled { get; set; }
    public int NostroMatched { get; set; }
    public int NostroUnmatched { get; set; }
    public int NostroExceptions { get; set; }

    // Financial summary
    public decimal TotalAmountSettled { get; set; }
    public decimal TotalAmountCorrected { get; set; }
    public string? PrimaryCurrency { get; set; }

    // Unified view
    public List<PaymentUnifiedView> UnifiedView { get; set; } = new();

    // Errors
    public List<string> Errors { get; set; } = new();
    public string? LickSignature { get; set; }
}

/// <summary>
/// Unified view of a payment — marrying settlement, nostro recon, and payment state
/// into a single record for total visibility.
/// </summary>
public class PaymentUnifiedView
{
    public string PaymentId { get; set; } = string.Empty;
    public string? KoreId { get; set; }
    public string? UETR { get; set; }

    // Payment details
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Rail { get; set; } = string.Empty;
    public string? SourceAccount { get; set; }
    public string? DestinationAccount { get; set; }
    public string? BeneficiaryName { get; set; }
    public string? SenderInstitution { get; set; }
    public string? ReceiverInstitution { get; set; }

    // State
    public string PreviousState { get; set; } = string.Empty;
    public string CurrentState { get; set; } = string.Empty;
    public string VisibilityState { get; set; } = string.Empty;
    public bool IsFrozen { get; set; }

    // Nostro reconciliation
    public string NostroReconStatus { get; set; } = "Pending";
    public string? NostroAccountId { get; set; }
    public bool NostroMatched { get; set; }
    public string? NostroMismatchReason { get; set; }

    // Settlement
    public string SettlementStatus { get; set; } = "Pending";
    public string? SettlementBatchId { get; set; }
    public string? SettlementTxHash { get; set; }
    public DateTime? SettledAt { get; set; }

    // Correction
    public bool WasCorrected { get; set; }
    public string? CorrectionReason { get; set; }
    public string? CorrectionAction { get; set; }

    // Timestamps
    public DateTime CreatedAt { get; set; }
    public DateTime? UpdatedAt { get; set; }
    public DateTime? ReconciledAt { get; set; }

    // Audit
    public string? AuditTrailId { get; set; }
    public string? LickSignature { get; set; }
}

/// <summary>
/// Request to get the unified view of all payments with their nostro recon and settlement status.
/// </summary>
public class UnifiedViewRequest
{
    public string? BankId { get; set; }
    public string? Currency { get; set; }
    public string? Status { get; set; }
    public string? NostroReconStatus { get; set; }
    public string? SettlementStatus { get; set; }
    public DateTime? FromDate { get; set; }
    public DateTime? ToDate { get; set; }
    public int Limit { get; set; } = 500;
}

/// <summary>
/// Unified view response with aggregated totals.
/// </summary>
public class UnifiedViewResponse
{
    public bool Success { get; set; }
    public int TotalPayments { get; set; }
    public decimal TotalAmount { get; set; }
    public string? Currency { get; set; }

    // Breakdown by status
    public int Reconciled { get; set; }
    public int Settled { get; set; }
    public int Pending { get; set; }
    public int Failed { get; set; }
    public int Corrected { get; set; }

    // Nostro positions
    public List<NostroPositionSummary> NostroPositions { get; set; } = new();

    // Payments
    public List<PaymentUnifiedView> Payments { get; set; } = new();

    public DateTime GeneratedAt { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Summary of a nostro account position for the unified view.
/// </summary>
public class NostroPositionSummary
{
    public string NostroId { get; set; } = string.Empty;
    public string BankId { get; set; } = string.Empty;
    public string CorrespondentBankId { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public decimal Balance { get; set; }
    public decimal AvailableBalance { get; set; }
    public decimal PendingIn { get; set; }
    public decimal PendingOut { get; set; }
    public string ReconStatus { get; set; } = "Pending";
    public int MatchedTransactions { get; set; }
    public int UnmatchedTransactions { get; set; }
    public DateTime? LastReconciledAt { get; set; }
}
