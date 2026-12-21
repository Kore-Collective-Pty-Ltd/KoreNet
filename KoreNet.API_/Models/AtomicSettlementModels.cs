using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;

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

    public class AtomicSettlementExecutionRequest
    {
        public string SettlementId { get; set; } = string.Empty;
        public decimal ObligeeAmount { get; set; }
        public decimal LenderAmount { get; set; }
        public string Currency { get; set; } = "USD";
        public string? LickSignature { get; set; }
        public string? SourceChain { get; set; }
        public string? DestinationChain { get; set; }
        public string? SourceAddress { get; set; }
        public string? ObligeeAddress { get; set; }
        public string? LenderAddress { get; set; }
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
        public string? NostroAccountOverride { get; set; }
        public string? TreasuryAccountOverride { get; set; }
        /// <summary>Optional payment-specific GL account override. When absent, GL posting
        /// resolves through exact mapping → bank auto-resolution → currency default → suspense.</summary>
        public string? GlAccountOverride { get; set; }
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

        /// <summary>GL account actually selected for the posting.</summary>
        public string GlAccount { get; set; } = string.Empty;
        /// <summary>Human/audit transparent resolution tier, for example TIER_2_BANK_AUTO_RESOLUTION.</summary>
        public string GlResolutionTier { get; set; } = string.Empty;
        public int GlResolutionTierNumber { get; set; }
        /// <summary>Originally requested or unresolved payment/bank/currency reference.</summary>
        public string OriginalGlAccountReference { get; set; } = string.Empty;
        /// <summary>Backing source row/service/config that supplied the resolved account.</summary>
        public string GlResolutionSource { get; set; } = string.Empty;
        /// <summary>Ordered tier decisions and lookup outcomes; never hidden when fallback occurs.</summary>
        public List<string> GlResolutionProvenance { get; set; } = new();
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

    // ── Bank Document Retrieval ──

    /// <summary>
    /// Request to retrieve bank-issued documents (POPs, slips, replies) for one or more payments
    /// from the sender's bank connector. Documents are returned as raw bank-issued TXT files
    /// and bank-branded PDF versions, zipped with folder structure:
    /// /{receiving_bank}/{payment_id}/documents
    /// </summary>
    public class BankDocumentRetrievalRequest
    {
        public List<string> PaymentIds { get; set; } = new();
        public string SenderBankCode { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public string BatchId { get; set; } = string.Empty;
        public string RemediationId { get; set; } = string.Empty;
        public bool IncludeProofOfPayment { get; set; } = true;
        public bool IncludePaymentSlips { get; set; } = true;
        public bool IncludeBankReplies { get; set; } = true;
        public bool IncludeMT103Confirmation { get; set; } = true;
        public bool IncludePacs008Confirmation { get; set; } = true;
        public bool IncludeComplianceCertificate { get; set; } = true;
        public bool IncludeSettlementConfirmation { get; set; } = true;
        public string Actor { get; set; } = "SYSTEM";
    }

    /// <summary>
    /// Result of bank document retrieval including ZIP archive bytes.
    /// </summary>
    public class BankDocumentRetrievalResult
    {
        public bool Success { get; set; }
        public string RetrievalId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public int TotalPayments { get; set; }
        public int DocumentsRetrieved { get; set; }
        public int DocumentsFailed { get; set; }
        public string ZipFileName { get; set; } = string.Empty;
        [JsonIgnore]
        public byte[] ZipArchiveBytes { get; set; } = Array.Empty<byte>();
        public List<PaymentDocumentPackage> PaymentPackages { get; set; } = new();
        public List<string> Errors { get; set; } = new();
        public List<string> AuditTrail { get; set; } = new();
        public DateTime RetrievedAt { get; set; }
    }

    /// <summary>
    /// Document package for a single payment, organized by receiving bank.
    /// </summary>
    public class PaymentDocumentPackage
    {
        public string PaymentId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string SenderBankCode { get; set; } = string.Empty;
        public string SenderBankName { get; set; } = string.Empty;
        public string ReceivingBankCode { get; set; } = string.Empty;
        public string ReceivingBankName { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string FolderPath { get; set; } = string.Empty;
        public List<BankDocument> Documents { get; set; } = new();
    }

    /// <summary>
    /// A single bank-issued document in both raw TXT and branded PDF formats.
    /// </summary>
    public class BankDocument
    {
        public string DocumentId { get; set; } = string.Empty;
        public string DocumentType { get; set; } = string.Empty;
        public string DocumentName { get; set; } = string.Empty;
        public string RawTextFileName { get; set; } = string.Empty;
        [JsonIgnore]
        public byte[] RawTextContent { get; set; } = Array.Empty<byte>();
        public string BrandedPdfFileName { get; set; } = string.Empty;
        [JsonIgnore]
        public byte[] BrandedPdfContent { get; set; } = Array.Empty<byte>();
        public string BankBranding { get; set; } = string.Empty;
        public bool IsVerifiable { get; set; } = true;
        public bool IsUntouched { get; set; } = true;
        public string SourceHash { get; set; } = string.Empty;
        public DateTime RetrievedAt { get; set; }
    }

    public class PaymentDetailInfo
    {
        public string PaymentId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string ReceivingBankCode { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
    }
}
