using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace PaymentFinality.Module.Services.External
{
    /// <summary>
    /// External service interfaces for real integrations.
    /// These interfaces abstract the external dependencies for:
    /// - Nostro balance queries
    /// - GL balance queries
    /// - Sub-ledger balance queries
    /// - Notification/escalation
    /// - Audit logging
    /// - Compliance checks
    /// - Message bus publishing
    /// 
    /// Version 7.7.7 - Production Ready
    /// </summary>

    #region Nostro Balance Service

    /// <summary>
    /// Interface for querying Nostro account balances from core banking.
    /// Integrates with Fabric.Data gRPC service for real balance data.
    /// </summary>
    public interface INostroBalanceService
    {
        Task<NostroBalanceResult> GetNostroBalanceAsync(NostroBalanceRequest request, CancellationToken ct = default);
        Task<NostroStatementResult> GetNostroStatementAsync(string nostroAccountRef, DateTime fromDate, DateTime toDate, CancellationToken ct = default);
        Task<bool> VerifyNostroConfirmationAsync(string nostroAccountRef, string statementRef, decimal expectedAmount, CancellationToken ct = default);
    }

    public class NostroBalanceRequest
    {
        public string NostroAccountRef { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public DateTime? AsOfDate { get; set; }
        public string? VaultId { get; set; }
    }

    public class NostroBalanceResult
    {
        public bool Success { get; set; }
        public string NostroAccountRef { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal PendingCredits { get; set; }
        public decimal PendingDebits { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime BalanceAsOf { get; set; }
        public string? LastStatementRef { get; set; }
        public DateTime? LastStatementDate { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class NostroStatementResult
    {
        public bool Success { get; set; }
        public string NostroAccountRef { get; set; } = string.Empty;
        public string StatementRef { get; set; } = string.Empty;
        public decimal OpeningBalance { get; set; }
        public decimal ClosingBalance { get; set; }
        public List<NostroStatementEntry> Entries { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class NostroStatementEntry
    {
        public string EntryRef { get; set; } = string.Empty;
        public DateTime ValueDate { get; set; }
        public string DebitCredit { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? Reference { get; set; }
        public string? Description { get; set; }
    }

    #endregion

    #region GL Balance Service

    /// <summary>
    /// Interface for querying General Ledger balances from core banking.
    /// Integrates with Treasury module for real GL data.
    /// </summary>
    public interface IGLBalanceService
    {
        Task<GLBalanceResult> GetGLBalanceAsync(GLBalanceRequest request, CancellationToken ct = default);
        Task<GLPostingResult> GetGLPostingAsync(string glPostingRef, CancellationToken ct = default);
        Task<bool> VerifyGLPostingAsync(string glAccount, string postingRef, decimal expectedAmount, CancellationToken ct = default);
        Task<GLAccountSummary> GetGLAccountSummaryAsync(string glAccount, DateTime? asOfDate, CancellationToken ct = default);
    }

    public class GLBalanceRequest
    {
        public string GLAccount { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public DateTime? AsOfDate { get; set; }
        public string? CostCenter { get; set; }
    }

    public class GLBalanceResult
    {
        public bool Success { get; set; }
        public string GLAccount { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public decimal DebitBalance { get; set; }
        public decimal CreditBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime BalanceAsOf { get; set; }
        public int TransactionCount { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class GLPostingResult
    {
        public bool Success { get; set; }
        public string PostingRef { get; set; } = string.Empty;
        public string GLAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string DebitCredit { get; set; } = string.Empty;
        public DateTime PostedAt { get; set; }
        public string? JournalRef { get; set; }
        public string? Description { get; set; }
        public string Status { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class GLAccountSummary
    {
        public string GLAccount { get; set; } = string.Empty;
        public string AccountName { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public decimal CurrentBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public int SubledgerCount { get; set; }
        public decimal SubledgerTotalBalance { get; set; }
        public bool IsReconciled { get; set; }
        public DateTime? LastReconciledAt { get; set; }
    }

    #endregion

    #region Subledger Balance Service

    /// <summary>
    /// Interface for querying Sub-ledger balances from core banking.
    /// Integrates with customer account systems for real sub-ledger data.
    /// </summary>
    public interface ISubledgerBalanceService
    {
        Task<SubledgerBalanceResult> GetSubledgerBalanceAsync(SubledgerBalanceRequest request, CancellationToken ct = default);
        Task<SubledgerPostingResult> GetSubledgerPostingAsync(string subledgerPostingRef, CancellationToken ct = default);
        Task<bool> VerifySubledgerPostingAsync(string subledgerAccount, string postingRef, decimal expectedAmount, CancellationToken ct = default);
        Task<SubledgerSumResult> GetSubledgerSumForGLAsync(string glAccount, string currency, DateTime? asOfDate, CancellationToken ct = default);
    }

    public class SubledgerBalanceRequest
    {
        public string SubledgerAccount { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public DateTime? AsOfDate { get; set; }
        public string? CustomerId { get; set; }
    }

    public class SubledgerBalanceResult
    {
        public bool Success { get; set; }
        public string SubledgerAccount { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal HeldBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime BalanceAsOf { get; set; }
        public string? CustomerId { get; set; }
        public string? CustomerName { get; set; }
        public string? ParentGLAccount { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SubledgerPostingResult
    {
        public bool Success { get; set; }
        public string PostingRef { get; set; } = string.Empty;
        public string SubledgerAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string DebitCredit { get; set; } = string.Empty;
        public DateTime PostedAt { get; set; }
        public string? Reference { get; set; }
        public string? Description { get; set; }
        public string Status { get; set; } = string.Empty;
        public bool IsVisibleToCustomer { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SubledgerSumResult
    {
        public bool Success { get; set; }
        public string GLAccount { get; set; } = string.Empty;
        public decimal TotalBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public int SubledgerCount { get; set; }
        public DateTime CalculatedAt { get; set; }
        public List<SubledgerSummaryEntry> Subledgers { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class SubledgerSummaryEntry
    {
        public string SubledgerAccount { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public string? CustomerId { get; set; }
    }

    #endregion

    #region Notification Service

    /// <summary>
    /// Interface for sending notifications and alerts.
    /// Integrates with Azure Service Bus and notification systems.
    /// </summary>
    public interface IFinalityNotificationService
    {
        Task<NotificationResult> SendAlertAsync(AlertNotificationRequest request, CancellationToken ct = default);
        Task<NotificationResult> SendEscalationNotificationAsync(EscalationNotificationRequest request, CancellationToken ct = default);
        Task<NotificationResult> SendStatusUpdateAsync(StatusUpdateNotificationRequest request, CancellationToken ct = default);
        Task<NotificationResult> SendComplianceAlertAsync(ComplianceAlertRequest request, CancellationToken ct = default);
    }

    public class AlertNotificationRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string AlertType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public List<string> Recipients { get; set; } = new();
        public Dictionary<string, object>? Context { get; set; }
    }

    public class EscalationNotificationRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string EscalationId { get; set; } = string.Empty;
        public int EscalationTier { get; set; }
        public string TierName { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public List<string> EscalationTargets { get; set; } = new();
    }

    public class StatusUpdateNotificationRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string PreviousState { get; set; } = string.Empty;
        public string NewState { get; set; } = string.Empty;
        public string? Reason { get; set; }
        public bool NotifyCustomer { get; set; }
        public string? CustomerId { get; set; }

        /// <summary>
        /// Reference to the settlement/finality evidence backing this state
        /// transition (e.g. settlement artifact ref, IMAD/OMAD, reconciliation
        /// ref, evidence pack id). Callers should populate this from the
        /// PaymentFinalityEntity record when one exists; it is published as
        /// null when absent — never fabricated.
        /// </summary>
        public string? EvidenceReference { get; set; }

        /// <summary>
        /// Identifier of the finality vector/projection that produced this
        /// transition, when the data model carries one. Null when absent.
        /// </summary>
        public string? FinalityVectorId { get; set; }

        /// <summary>
        /// Finality state recorded on the payment/finality record at the time
        /// of the transition (e.g. CurrentState / ECONOMICALLY_FINAL). Null
        /// when no record was loaded.
        /// </summary>
        public string? FinalityState { get; set; }

        /// <summary>
        /// Whether the underlying payment is a simulation. Null when the
        /// record does not carry this flag — do not assume false.
        /// </summary>
        public bool? Simulation { get; set; }

        /// <summary>
        /// Whether the transition evidence has been verified. Null when the
        /// record does not carry this flag — do not assume true.
        /// </summary>
        public bool? Verified { get; set; }
    }

    public class ComplianceAlertRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string AlertType { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public List<string> RequiredActions { get; set; } = new();
    }

    public class NotificationResult
    {
        public bool Success { get; set; }
        public string NotificationId { get; set; } = string.Empty;
        public DateTime SentAt { get; set; }
        public List<string> DeliveredTo { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    #endregion

    #region Customer Portal Service

    /// <summary>
    /// Interface for customer portal visibility operations.
    /// Ensures funds are visible/not visible based on finality state.
    /// </summary>
    public interface ICustomerPortalService
    {
        Task<PortalVisibilityResult> SetFundsVisibilityAsync(string koreId, string customerId, bool visible, CancellationToken ct = default);
        Task<PortalVisibilityResult> GetFundsVisibilityAsync(string koreId, string customerId, CancellationToken ct = default);
        Task<CustomerBalanceResult> GetCustomerBalanceAsync(string customerId, string currency, CancellationToken ct = default);
        Task<WithdrawalEligibilityResult> CheckWithdrawalEligibilityAsync(string koreId, string customerId, decimal amount, CancellationToken ct = default);
        Task<PledgeEligibilityResult> CheckPledgeEligibilityAsync(string koreId, string customerId, decimal amount, CancellationToken ct = default);
    }

    public class PortalVisibilityResult
    {
        public bool Success { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string CustomerId { get; set; } = string.Empty;
        public bool IsVisible { get; set; }
        public DateTime UpdatedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CustomerBalanceResult
    {
        public bool Success { get; set; }
        public string CustomerId { get; set; } = string.Empty;
        public decimal TotalBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal PendingBalance { get; set; }
        public decimal HeldBalance { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime AsOf { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class WithdrawalEligibilityResult
    {
        public bool Success { get; set; }
        public bool IsEligible { get; set; }
        public decimal MaxWithdrawableAmount { get; set; }
        public List<string> BlockingReasons { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class PledgeEligibilityResult
    {
        public bool Success { get; set; }
        public bool IsEligible { get; set; }
        public decimal MaxPledgeableAmount { get; set; }
        public List<string> BlockingReasons { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    #endregion

    #region Legal Ownership Service

    /// <summary>
    /// Interface for legal ownership establishment and verification.
    /// Integrates with compliance and legal systems.
    /// </summary>
    public interface ILegalOwnershipService
    {
        Task<LegalOwnershipResult> EstablishOwnershipAsync(EstablishOwnershipRequest request, CancellationToken ct = default);
        Task<LegalOwnershipResult> VerifyOwnershipAsync(string koreId, string customerId, CancellationToken ct = default);
        Task<OwnershipTransferResult> TransferOwnershipAsync(OwnershipTransferRequest request, CancellationToken ct = default);
    }

    public class EstablishOwnershipRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string CustomerId { get; set; } = string.Empty;
        public string OwnershipClass { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? LegalBasis { get; set; }
        public Dictionary<string, object>? Evidence { get; set; }
    }

    public class LegalOwnershipResult
    {
        public bool Success { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public string OwnershipRef { get; set; } = string.Empty;
        public string OwnershipClass { get; set; } = string.Empty;
        public string CustomerId { get; set; } = string.Empty;
        public bool IsEstablished { get; set; }
        public DateTime EstablishedAt { get; set; }
        public string? LegalBasis { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class OwnershipTransferRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string FromCustomerId { get; set; } = string.Empty;
        public string ToCustomerId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
        public string AuthorizedBy { get; set; } = string.Empty;
    }

    public class OwnershipTransferResult
    {
        public bool Success { get; set; }
        public string TransferRef { get; set; } = string.Empty;
        public DateTime TransferredAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion

    #region Settlement Artifact Service

    /// <summary>
    /// Interface for settlement artifact verification.
    /// Verifies MT202, IMAD, OMAD, and other settlement proofs.
    /// </summary>
    public interface ISettlementArtifactService
    {
        Task<ArtifactVerificationResult> VerifySettlementArtifactAsync(VerifyArtifactRequest request, CancellationToken ct = default);
        Task<ArtifactRetrievalResult> RetrieveSettlementArtifactAsync(string settlementRef, string artifactType, CancellationToken ct = default);
        Task<string> ComputeArtifactHashAsync(byte[] artifactData, CancellationToken ct = default);
    }

    public class VerifyArtifactRequest
    {
        public string SettlementRef { get; set; } = string.Empty;
        public string ArtifactType { get; set; } = string.Empty;
        public string? ExpectedHash { get; set; }
        public decimal? ExpectedAmount { get; set; }
        public string? ExpectedCurrency { get; set; }
    }

    public class ArtifactVerificationResult
    {
        public bool Success { get; set; }
        public bool IsVerified { get; set; }
        public string SettlementRef { get; set; } = string.Empty;
        public string ArtifactType { get; set; } = string.Empty;
        public string ArtifactHash { get; set; } = string.Empty;
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public DateTime? SettledAt { get; set; }
        public List<string> VerificationIssues { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class ArtifactRetrievalResult
    {
        public bool Success { get; set; }
        public string SettlementRef { get; set; } = string.Empty;
        public string ArtifactType { get; set; } = string.Empty;
        public byte[]? ArtifactData { get; set; }
        public string? ArtifactHash { get; set; }
        public DateTime? RetrievedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    #endregion
}
