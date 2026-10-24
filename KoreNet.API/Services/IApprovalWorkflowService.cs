using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IApprovalWorkflowService
    {
        Task<ApprovalRequest> InitiatePaymentApprovalAsync(PaymentInitiationRequest request, string initiatedBy);

        /// <summary>
        /// Create a mandatory per-payment approval keyed by the settlement PaymentId (koreId).
        /// Never auto-approves — always starts Pending and requires the supplied approvers to
        /// vote it through. UETR + beneficiary are stored in metadata for the force-settle gate's
        /// cross-check. Approver identities are provided by the caller, never fabricated.
        /// </summary>
        Task<ApprovalRequest> CreatePaymentApprovalAsync(PaymentApprovalCreateRequest request, string initiatedBy, CancellationToken cancellationToken = default);
        Task<ApprovalRequest> CreateKoreBankTransferReviewAsync(KoreBankTransferReviewRequest request, CancellationToken cancellationToken = default);

        /// <summary>
        /// Create a Pending maker-checker approval for one crypto withdrawal. Requires one
        /// CHECKER vote from someone other than <paramref name="initiatedBy"/>; never auto-approves.
        /// </summary>
        Task<ApprovalRequest> CreateCryptoWithdrawalApprovalAsync(
            CryptoWithdrawalApprovalCreateRequest request,
            string initiatedBy,
            CancellationToken cancellationToken = default);
        Task<ApprovalRequest> GetApprovalRequestAsync(string requestId);
        Task<ApprovalRequest[]> GetPendingApprovalsForUserAsync(
            string userId,
            IReadOnlyCollection<string>? userRoles = null);
        Task<ApprovalRequest> SubmitVoteAsync(
            string requestId,
            ApprovalVoteRequest vote,
            string voterId,
            IReadOnlyCollection<string>? voterRoles = null);
        Task<bool> IsPaymentApprovedAsync(string requestId);

        /// <summary>
        /// Look up the approval request bound to a specific payment (by PaymentId, optionally
        /// cross-checked against UETR). Returns null when no approval exists for the payment.
        /// Backs the per-payment force-settle gate and survives into Approved/Executed status
        /// (unlike the pending queue). Never throws for a missing payment — returns null.
        /// </summary>
        Task<ApprovalRequest?> GetApprovalByPaymentAsync(string paymentId, string? uetr = null, CancellationToken cancellationToken = default);

        /// <summary>
        /// Marks an approval as consumed (Status = Executed) so it cannot authorize a second
        /// settlement — single-use enforcement for the per-payment gate. Returns false if the
        /// request does not exist.
        /// </summary>
        Task<bool> MarkApprovalExecutedAsync(string requestId, CancellationToken cancellationToken = default);
        Task<ApprovalRule[]> GetApprovalRulesAsync();
        Task<ApprovalRule> CreateApprovalRuleAsync(ApprovalRule rule);
        Task<ApprovalRule> UpdateApprovalRuleAsync(ApprovalRule rule);
        Task<bool> DeleteApprovalRuleAsync(string ruleId);
        Task<ApprovalNotification[]> GetNotificationsForUserAsync(string userId);
        Task<bool> MarkNotificationAsReadAsync(string notificationId);
        Task ProcessExpiredApprovalsAsync();
        Task<ApprovalRequest[]> GetApprovalQueueAsync(int limit = 100, CancellationToken cancellationToken = default);
    }
}
