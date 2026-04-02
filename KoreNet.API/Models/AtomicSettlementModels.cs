using System;
using System.Collections.Generic;

namespace KoreNet.API.Models
{
    public class FedNowSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string FromAccount { get; set; } = string.Empty;
        public string ToAccount { get; set; } = string.Empty;
        public string Currency { get; set; } = "USD";
    }

    public class RippleNetSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string SourceCurrency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
        public string CorridorId { get; set; } = string.Empty;
    }

    public class CBDCSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string CBDCType { get; set; } = string.Empty;
        public string FromWallet { get; set; } = string.Empty;
        public string ToWallet { get; set; } = string.Empty;
    }

    public class AtomicSettlementResult
    {
        public bool Success { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public decimal TotalAmount { get; set; }
        public decimal ObligeeAmount { get; set; }
        public decimal LenderAmount { get; set; }
    }

    // ── Infinity Fund Settlement ──

    /// <summary>
    /// Request to execute an atomic settlement that pulls funds from the Infinity treasury.
    /// </summary>
    public class InfinityFundSettlementRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string SourceBankCode { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string DestinationBankSwift { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string NostroAccountOverride { get; set; } = string.Empty;
        public string TreasuryAccountOverride { get; set; } = string.Empty;
        public string SettlementRail { get; set; } = "SAMOS";
        public string Actor { get; set; } = "SYSTEM";
        public bool RunPrePaymentTest { get; set; } = true;
    }

    /// <summary>
    /// Result of an Infinity fund atomic settlement including fund allocation breakdown.
    /// </summary>
    public class InfinityFundSettlementResult
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public decimal TotalAmount { get; set; }
        public decimal FromInfinityFunds { get; set; }
        public decimal FromAvailableFunds { get; set; }
        public string SourceBankCode { get; set; } = string.Empty;
        public string NostroAccountUsed { get; set; } = string.Empty;
        public string TreasuryAccountUsed { get; set; } = string.Empty;
        public string SettlementRail { get; set; } = string.Empty;
        public PrePaymentTestResult? PrePaymentTest { get; set; }
        public DateTime ExecutedAt { get; set; }
        public List<string> AuditTrail { get; set; } = new();
        public List<LedgerPostingRecord> LedgerPostings { get; set; } = new();
    }

    // ── Pre-Payment Test ──

    /// <summary>
    /// Request to execute a preliminary 100K pre-payment test before the real payment.
    /// Validates the full settlement path end-to-end with a small test amount.
    /// </summary>
    public class PrePaymentTestRequest
    {
        public string ParentSettlementId { get; set; } = string.Empty;
        public decimal TestAmount { get; set; } = 100_000m;
        public string Currency { get; set; } = "USD";
        public string SourceBankCode { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string DestinationBankSwift { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string SettlementRail { get; set; } = "SAMOS";
        public string Actor { get; set; } = "SYSTEM";
    }

    /// <summary>
    /// Result of a preliminary pre-payment test.
    /// </summary>
    public class PrePaymentTestResult
    {
        public bool Success { get; set; }
        public string TestTransactionId { get; set; } = string.Empty;
        public string TestUetr { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public decimal TestAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public DateTime? ConfirmedAt { get; set; }
        public PrePaymentValidation Validation { get; set; } = new();
        public List<string> AuditTrail { get; set; } = new();
    }

    /// <summary>
    /// Validation checks performed during the pre-payment test.
    /// </summary>
    public class PrePaymentValidation
    {
        public bool LiquidityCheckPassed { get; set; }
        public bool ComplianceCheckPassed { get; set; }
        public bool SanctionsScreenPassed { get; set; }
        public bool SettlementRailReachable { get; set; }
        public bool DestinationAccountValid { get; set; }
        public bool NostroAccountFunded { get; set; }
        public bool GovernanceGatePassed { get; set; }
        public bool SettlementReleaseGatePassed { get; set; }
        public bool UllBroadcastSucceeded { get; set; }
        public bool LedgerPostingSucceeded { get; set; }
        public bool AllChecksPassed =>
            LiquidityCheckPassed && ComplianceCheckPassed && SanctionsScreenPassed &&
            SettlementRailReachable && DestinationAccountValid && NostroAccountFunded &&
            GovernanceGatePassed && SettlementReleaseGatePassed &&
            UllBroadcastSucceeded && LedgerPostingSucceeded;
    }

    /// <summary>
    /// Record of a ledger posting created during settlement.
    /// </summary>
    public class LedgerPostingRecord
    {
        public string LedgerName { get; set; } = string.Empty;
        public string PostingId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime PostedAt { get; set; }
    }

    // ── Batch Settlement ──

    /// <summary>
    /// Request to execute atomic settlements for multiple payments,
    /// each preceded by its own 100K pre-payment test.
    /// </summary>
    public class BatchAtomicSettlementRequest
    {
        public string BatchId { get; set; } = string.Empty;
        public List<InfinityFundSettlementRequest> Payments { get; set; } = new();
        public bool AbortOnPrePaymentFailure { get; set; } = true;
        public string Actor { get; set; } = "SYSTEM";
    }

    /// <summary>
    /// Result of a batch atomic settlement execution.
    /// </summary>
    public class BatchAtomicSettlementResult
    {
        public bool Success { get; set; }
        public string BatchId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public int TotalPayments { get; set; }
        public int SuccessfulPayments { get; set; }
        public int FailedPayments { get; set; }
        public int PrePaymentTestsPassed { get; set; }
        public int PrePaymentTestsFailed { get; set; }
        public decimal TotalAmountSettled { get; set; }
        public decimal TotalFromInfinityFunds { get; set; }
        public decimal TotalFromAvailableFunds { get; set; }
        public List<InfinityFundSettlementResult> Results { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    // ── Payment Remediation (Sim → Prod) ──

    /// <summary>
    /// Request to remediate existing payments: convert simulations to production,
    /// re-originate from active treasury accounts using Infinity funds,
    /// with superadmin override + full apex sovereign authority + godmode.
    /// </summary>
    public class PaymentRemediationRequest
    {
        public List<string> PaymentIds { get; set; } = new();
        public string DefaultCurrency { get; set; } = "ZAR";
        public string DefaultBankCode { get; set; } = string.Empty;
        public decimal DefaultAmount { get; set; }
        public Dictionary<string, string> PaymentCurrencies { get; set; } = new();
        public Dictionary<string, decimal> PaymentAmounts { get; set; } = new();
        public string Actor { get; set; } = "SYSTEM";
    }

    /// <summary>
    /// Result of remediating existing payments from simulation to production.
    /// </summary>
    public class PaymentRemediationResult
    {
        public string RemediationId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Status { get; set; } = string.Empty;
        public int TotalPayments { get; set; }
        public int RemediatedCount { get; set; }
        public int FailedCount { get; set; }
        public decimal TotalFromInfinityFunds { get; set; }
        public decimal TotalFromAvailableFunds { get; set; }
        public List<RemediatedPaymentRecord> RemediatedPayments { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public List<string> AuditTrail { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }

    /// <summary>
    /// Record of a single remediated payment that was converted from simulation to production.
    /// </summary>
    public class RemediatedPaymentRecord
    {
        public string OriginalPaymentId { get; set; } = string.Empty;
        public string NewTransactionId { get; set; } = string.Empty;
        public string NewUetr { get; set; } = string.Empty;
        public string NewKoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string OriginatorBankCode { get; set; } = string.Empty;
        public string OriginatorTreasuryAccount { get; set; } = string.Empty;
        public string OriginatorNostroAccount { get; set; } = string.Empty;
        public decimal FromInfinityFunds { get; set; }
        public decimal FromAvailableFunds { get; set; }
        public string PreviousMode { get; set; } = "SIMULATION";
        public string CurrentMode { get; set; } = "PRODUCTION";
        public string SettlementRail { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime RemediatedAt { get; set; }
    }
}
