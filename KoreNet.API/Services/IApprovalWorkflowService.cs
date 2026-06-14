using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IApprovalWorkflowService
    {
        Task<ApprovalRequest> InitiatePaymentApprovalAsync(PaymentInitiationRequest request, string initiatedBy);
        Task<ApprovalRequest> GetApprovalRequestAsync(string requestId);
        Task<ApprovalRequest[]> GetPendingApprovalsForUserAsync(string userId);
        Task<ApprovalRequest> SubmitVoteAsync(string requestId, ApprovalVoteRequest vote, string voterId);
        Task<bool> IsPaymentApprovedAsync(string requestId);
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
