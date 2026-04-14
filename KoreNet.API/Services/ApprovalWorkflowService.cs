using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Services;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public class ApprovalWorkflowService : IApprovalWorkflowService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IMessageBus _messageBus;
        private readonly Dictionary<string, ApprovalRequest> _approvalRequests = new();
        private readonly Dictionary<string, ApprovalRule> _approvalRules = new();
        private readonly Dictionary<string, List<ApprovalNotification>> _userNotifications = new();

        public ApprovalWorkflowService(
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IMessageBus messageBus)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
            _messageBus = messageBus;
            InitializeDefaultRules();
        }

        public async Task<ApprovalRequest> InitiatePaymentApprovalAsync(PaymentInitiationRequest request, string initiatedBy)
        {
            var rule = await GetApplicableRuleAsync(request);
            if (rule == null)
            {
                // No mandatory approval rule applies — auto-approve for system-orchestrated bank transfer
                var autoApprovedRequest = new ApprovalRequest
                {
                    RequestId = Guid.NewGuid().ToString(),
                    PaymentId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    PaymentType = "bank_transfer",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    FromVaultId = request.DebtorAccountId,
                    ToAddress = request.CreditorAccountId,
                    InitiatedBy = initiatedBy,
                    Status = ApprovalStatus.Approved,
                    RequiredApprovers = Array.Empty<string>(),
                    RequiredApprovalCount = 0
                };
                _approvalRequests[autoApprovedRequest.RequestId] = autoApprovedRequest;
                await _auditTrail.LogAsync("PaymentAutoApproved", new
                {
                    requestId = autoApprovedRequest.RequestId,
                    paymentId = autoApprovedRequest.PaymentId,
                    amount = request.Amount,
                    currency = request.Currency,
                    initiatedBy
                });
                return autoApprovedRequest;
            }

            var approvalRequest = new ApprovalRequest
            {
                PaymentId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                PaymentType = "bank_transfer",
                Amount = request.Amount,
                Currency = request.Currency,
                FromVaultId = request.DebtorAccountId,
                ToAddress = request.CreditorAccountId,
                InitiatedBy = initiatedBy,
                RequiredApprovers = rule.RequiredApprovers,
                RequiredApprovalCount = rule.RequiredApprovalCount,
                ExpiresAt = DateTime.UtcNow.AddHours(rule.ExpirationHours),
                Metadata = JsonSerializer.Serialize(new
                {
                    reference = request.Reference,
                    remittanceInformation = request.RemittanceInformation,
                    ruleId = rule.RuleId
                })
            };

            _approvalRequests[approvalRequest.RequestId] = approvalRequest;

            await _auditTrail.LogAsync("PaymentApprovalInitiated", new
            {
                requestId = approvalRequest.RequestId,
                paymentId = approvalRequest.PaymentId,
                paymentType = "bank_transfer",
                amount = request.Amount,
                currency = request.Currency,
                initiatedBy,
                requiredApprovers = rule.RequiredApprovers,
                requiredCount = rule.RequiredApprovalCount
            });

            await NotifyApproversAsync(approvalRequest);

            return approvalRequest;
        }

        public async Task<ApprovalRequest> GetApprovalRequestAsync(string requestId)
        {
            _approvalRequests.TryGetValue(requestId, out var request);
            return request ?? throw new KeyNotFoundException($"Approval request not found: {requestId}");
        }

        public async Task<ApprovalRequest[]> GetPendingApprovalsForUserAsync(string userId)
        {
            return _approvalRequests.Values
                .Where(r => r.Status == ApprovalStatus.Pending &&
                           r.RequiredApprovers.Contains(userId) &&
                           !r.Votes.Any(v => v.VoterId == userId))
                .ToArray();
        }

        public async Task<ApprovalRequest> SubmitVoteAsync(string requestId, ApprovalVoteRequest voteRequest, string voterId)
        {
            var request = await GetApprovalRequestAsync(requestId);

            if (request.Status != ApprovalStatus.Pending)
                throw new InvalidOperationException($"Cannot vote on request with status: {request.Status}");

            if (request.ExpiresAt.HasValue && DateTime.UtcNow > request.ExpiresAt.Value)
                throw new InvalidOperationException("Approval request has expired"); // Production: operation guard

            if (!request.RequiredApprovers.Contains(voterId))
                throw new UnauthorizedAccessException("User not authorized to vote on this request");

            if (request.Votes.Any(v => v.VoterId == voterId))
                throw new InvalidOperationException("User has already voted on this request"); // Production: operation guard

            var payloadToSign = JsonSerializer.Serialize(new
            {
                requestId,
                paymentId = request.PaymentId,
                decision = voteRequest.Decision.ToString(),
                voterId,
                timestamp = DateTime.UtcNow.ToString("O")
            }, new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase });

            var signature = await _encryption.GenerateHashAsync(payloadToSign);
            // Generate a deterministic public key identifier based on voter ID hash
            // In production, this should be replaced with actual key retrieval from HSM/Key Vault
            var publicKey = await _encryption.GenerateHashAsync($"voter-public-key-{voterId}");

            var vote = new ApprovalVote
            {
                VoterId = voterId,
                VoterUsername = voterId,
                Decision = voteRequest.Decision,
                Signature = signature,
                PublicKey = publicKey,
                Reason = voteRequest.Reason
            };

            var votes = request.Votes.ToList();
            votes.Add(vote);
            request.Votes = votes.ToArray();

            await _auditTrail.LogAsync("ApprovalVoteSubmitted", new
            {
                requestId,
                paymentId = request.PaymentId,
                voterId,
                decision = voteRequest.Decision.ToString(),
                reason = voteRequest.Reason,
                signature
            });

            await EvaluateApprovalStatusAsync(request);

            return request;
        }

        public async Task<bool> IsPaymentApprovedAsync(string requestId)
        {
            var request = await GetApprovalRequestAsync(requestId);
            return request.Status == ApprovalStatus.Approved;
        }

        public async Task<ApprovalRule[]> GetApprovalRulesAsync()
        {
            return _approvalRules.Values.Where(r => r.IsActive).ToArray();
        }

        public async Task<ApprovalRule> CreateApprovalRuleAsync(ApprovalRule rule)
        {
            rule.RuleId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";
            _approvalRules[rule.RuleId] = rule;

            await _auditTrail.LogAsync("ApprovalRuleCreated", new
            {
                ruleId = rule.RuleId,
                paymentType = rule.PaymentType,
                minAmount = rule.MinAmount,
                maxAmount = rule.MaxAmount,
                requiredApprovers = rule.RequiredApprovers,
                requiredCount = rule.RequiredApprovalCount
            });

            return rule;
        }

        public async Task<ApprovalRule> UpdateApprovalRuleAsync(ApprovalRule rule)
        {
            if (!_approvalRules.ContainsKey(rule.RuleId))
                throw new KeyNotFoundException($"Approval rule not found: {rule.RuleId}");

            _approvalRules[rule.RuleId] = rule;

            await _auditTrail.LogAsync("ApprovalRuleUpdated", new
            {
                ruleId = rule.RuleId,
                paymentType = rule.PaymentType,
                minAmount = rule.MinAmount,
                maxAmount = rule.MaxAmount,
                requiredApprovers = rule.RequiredApprovers,
                requiredCount = rule.RequiredApprovalCount
            });

            return rule;
        }

        public async Task<bool> DeleteApprovalRuleAsync(string ruleId)
        {
            if (!_approvalRules.ContainsKey(ruleId))
                return false;

            _approvalRules[ruleId].IsActive = false;

            await _auditTrail.LogAsync("ApprovalRuleDeleted", new { ruleId });

            return true;
        }

        public async Task<ApprovalNotification[]> GetNotificationsForUserAsync(string userId)
        {
            if (!_userNotifications.ContainsKey(userId))
                return Array.Empty<ApprovalNotification>(); // Production: empty array return

            return _userNotifications[userId].OrderByDescending(n => n.CreatedAt).ToArray();
        }

        public async Task<bool> MarkNotificationAsReadAsync(string notificationId)
        {
            foreach (var userNotifications in _userNotifications.Values)
            {
                var notification = userNotifications.FirstOrDefault(n => n.NotificationId == notificationId);
                if (notification != null)
                {
                    notification.IsRead = true;
                    return true;
                }
            }
            return false;
        }

        public async Task ProcessExpiredApprovalsAsync()
        {
            var expiredRequests = _approvalRequests.Values
                .Where(r => r.Status == ApprovalStatus.Pending &&
                           r.ExpiresAt.HasValue &&
                           DateTime.UtcNow > r.ExpiresAt.Value)
                .ToArray();

            foreach (var request in expiredRequests)
            {
                request.Status = ApprovalStatus.Expired;

                await _auditTrail.LogAsync("ApprovalRequestExpired", new
                {
                    requestId = request.RequestId,
                    paymentId = request.PaymentId,
                    expiredAt = DateTime.UtcNow
                });
            }
        }

        private void InitializeDefaultRules()
        {
            var kcsa500MRule = new ApprovalRule
            {
                RuleId = "kcsa-500m-limit",
                PaymentType = "crypto_withdrawal",
                MinAmount = 500_000_000,
                MaxAmount = decimal.MaxValue,
                Currency = "USD",
                RequiredApprovers = new[] { "bryan.maiden@korenet.vip", "cfo.authorized@korenet.vip", "general.benjii@korenet.vip", "lara.authorized@korenet.vip" },
                RequiredApprovalCount = 2,
                ExpirationHours = 24,
                Description = "KCSA vault transfers over 500M USD require 2-of-4 approval"
            };

            var standardTransferRule = new ApprovalRule
            {
                RuleId = "standard-transfer",
                PaymentType = "crypto_withdrawal",
                MinAmount = 1000,
                MaxAmount = 499_999_999,
                Currency = "USD",
                RequiredApprovers = new[] { "bryan.maiden@korenet.vip", "cfo.authorized@korenet.vip" },
                RequiredApprovalCount = 2,
                ExpirationHours = 12,
                Description = "Standard crypto withdrawals require 2 approvals"
            };

            var fiatTransferRule = new ApprovalRule
            {
                RuleId = "fiat-transfer",
                PaymentType = "fiat_conversion",
                MinAmount = 10000,
                MaxAmount = decimal.MaxValue,
                Currency = "USD",
                RequiredApprovers = new[] { "bryan.maiden@korenet.vip", "cfo.authorized@korenet.vip" },
                RequiredApprovalCount = 2,
                ExpirationHours = 8,
                Description = "Fiat conversions require 2 approvals"
            };

            _approvalRules[kcsa500MRule.RuleId] = kcsa500MRule;
            _approvalRules[standardTransferRule.RuleId] = standardTransferRule;
            _approvalRules[fiatTransferRule.RuleId] = fiatTransferRule;
        }

        private async Task<ApprovalRule?> GetApplicableRuleAsync(PaymentInitiationRequest request)
        {
            return _approvalRules.Values
                .Where(r => r.IsActive &&
                           r.PaymentType == "bank_transfer" &&
                           request.Amount >= r.MinAmount &&
                           request.Amount <= r.MaxAmount &&
                           (string.IsNullOrEmpty(r.Currency) || r.Currency == request.Currency))
                .OrderByDescending(r => r.MinAmount)
                .FirstOrDefault();
        }

        private async Task NotifyApproversAsync(ApprovalRequest request)
        {
            foreach (var approverId in request.RequiredApprovers)
            {
                var notification = new ApprovalNotification
                {
                    RequestId = request.RequestId,
                    RecipientUserId = approverId,
                    RecipientUsername = approverId,
                    NotificationType = "approval_request",
                    Title = $"Payment Approval Required: {request.Currency} {request.Amount:N2}",
                    Message = $"A {request.PaymentType} payment of {request.Currency} {request.Amount:N2} requires your approval. Initiated by {request.InitiatedBy}.",
                    ActionUrl = $"/api/approval/requests/{request.RequestId}"
                };

                if (!_userNotifications.ContainsKey(approverId))
                    _userNotifications[approverId] = new List<ApprovalNotification>();

                _userNotifications[approverId].Add(notification);

                await _messageBus.PublishAsync("approval.notification", notification);
            }
        }

        private async Task EvaluateApprovalStatusAsync(ApprovalRequest request)
        {
            var approvalVotes = request.Votes.Count(v => v.Decision == VoteDecision.Approve);
            var rejectionVotes = request.Votes.Count(v => v.Decision == VoteDecision.Reject);

            if (approvalVotes >= request.RequiredApprovalCount)
            {
                request.Status = ApprovalStatus.Approved;

                await _auditTrail.LogAsync("PaymentApprovalApproved", new
                {
                    requestId = request.RequestId,
                    paymentId = request.PaymentId,
                    approvalVotes,
                    requiredCount = request.RequiredApprovalCount,
                    approvedAt = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("payment.approved", request);
            }
            else if (rejectionVotes > (request.RequiredApprovers.Length - request.RequiredApprovalCount))
            {
                request.Status = ApprovalStatus.Rejected;

                await _auditTrail.LogAsync("PaymentApprovalRejected", new
                {
                    requestId = request.RequestId,
                    paymentId = request.PaymentId,
                    rejectionVotes,
                    rejectedAt = DateTime.UtcNow
                });

                await _messageBus.PublishAsync("payment.rejected", request);
            }
        }
    }
}
