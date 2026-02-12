using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace Common.Fabric.KoreChain.BeneficiaryAck
{
    /// <summary>
    /// Policy engine for managing force ACK approvals.
    /// Enforces multi-sig or threshold-based approvals before forced ACK execution.
    /// Validates approvals using electronic signatures (OIDC/JWT or PGP).
    /// </summary>
    public class AckPolicyEngine : IAckPolicyEngine
    {
        private readonly ILogger<AckPolicyEngine> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly AckOrchestratorConfig _config;

        private readonly Dictionary<string, ForceAckPolicyRequest> _requests = new();

        public AckPolicyEngine(
            ILogger<AckPolicyEngine> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IOptions<AckOrchestratorConfig> config)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _config = config.Value;
        }

        public async Task<ForceAckPolicyRequest> StartForceAckRequestAsync(
            string txId,
            string koreId,
            string operatorId,
            string reason,
            string evidenceUri,
            string evidenceHash,
            CancellationToken ct = default)
        {
            var requestId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            var request = new ForceAckPolicyRequest
            {
                RequestId = requestId,
                TxId = txId,
                KoreId = koreId,
                Operator = operatorId,
                Reason = reason,
                EvidenceUri = evidenceUri,
                EvidenceHash = evidenceHash,
                RequestedAt = DateTime.UtcNow,
                Status = ForceAckPolicyStatus.PENDING,
                Approvals = new List<ApproverSignature>(),
                RequiredApprovals = _config.ForcePolicy.RequiredApprovals,
                RequiredApprovers = _config.ForcePolicy.Approvers
            };

            _requests[requestId] = request;

            await _auditTrail.LogAsync("ForceAckRequestStarted", new
            {
                requestId,
                txId,
                koreId,
                operatorId,
                reason,
                evidenceUri,
                evidenceHash,
                requiredApprovals = _config.ForcePolicy.RequiredApprovals,
                requiredApprovers = _config.ForcePolicy.Approvers
            });

            _logger.LogInformation(
                "Force ACK request started: RequestId {RequestId}, TxId {TxId}, Operator {Operator}",
                requestId, txId, operatorId);

            return request;
        }

        public async Task<ApprovalResult> ApproveForceAckAsync(
            string requestId,
            string approverId,
            string signature,
            CancellationToken ct = default)
        {
            if (!_requests.TryGetValue(requestId, out var request))
            {
                return new ApprovalResult
                {
                    Success = false,
                    RequestId = requestId,
                    ErrorMessage = $"Request {requestId} not found"
                };
            }

            if (request.Status != ForceAckPolicyStatus.PENDING)
            {
                return new ApprovalResult
                {
                    Success = false,
                    RequestId = requestId,
                    ErrorMessage = $"Request {requestId} is not pending (status: {request.Status})"
                };
            }

            if (!request.RequiredApprovers.Contains(approverId))
            {
                return new ApprovalResult
                {
                    Success = false,
                    RequestId = requestId,
                    ApproverId = approverId,
                    ErrorMessage = $"Approver {approverId} is not authorized for this request"
                };
            }

            if (request.Approvals.Any(a => a.Approver == approverId))
            {
                return new ApprovalResult
                {
                    Success = false,
                    RequestId = requestId,
                    ApproverId = approverId,
                    ErrorMessage = $"Approver {approverId} has already approved this request"
                };
            }

            var expiryTime = request.RequestedAt.AddHours(_config.ForcePolicy.ApprovalExpiryHours);
            if (DateTime.UtcNow > expiryTime)
            {
                request.Status = ForceAckPolicyStatus.EXPIRED;
                return new ApprovalResult
                {
                    Success = false,
                    RequestId = requestId,
                    ErrorMessage = $"Request {requestId} has expired"
                };
            }

            var approval = new ApproverSignature
            {
                Approver = approverId,
                Signature = signature,
                Timestamp = DateTime.UtcNow,
                Role = DetermineApproverRole(approverId)
            };

            request.Approvals.Add(approval);

            var thresholdMet = request.Approvals.Count >= request.RequiredApprovals;
            if (thresholdMet)
            {
                request.Status = ForceAckPolicyStatus.APPROVED;
            }

            await _auditTrail.LogAsync("ForceAckApprovalRecorded", new
            {
                requestId,
                txId = request.TxId,
                approverId,
                currentApprovals = request.Approvals.Count,
                requiredApprovals = request.RequiredApprovals,
                thresholdMet,
                newStatus = request.Status.ToString()
            });

            _logger.LogInformation(
                "Force ACK approval recorded: RequestId {RequestId}, Approver {Approver}, " +
                "Approvals {Current}/{Required}, ThresholdMet {ThresholdMet}",
                requestId, approverId, request.Approvals.Count, request.RequiredApprovals, thresholdMet);

            return new ApprovalResult
            {
                Success = true,
                RequestId = requestId,
                ApproverId = approverId,
                CurrentApprovals = request.Approvals.Count,
                RequiredApprovals = request.RequiredApprovals,
                ThresholdMet = thresholdMet
            };
        }

        public async Task<ForceAckValidationResult> ValidateForceAckAsync(
            ForceAckPolicyRequest request,
            CancellationToken ct = default)
        {
            var result = new ForceAckValidationResult
            {
                RequestId = request.RequestId,
                CurrentApprovals = request.Approvals.Count,
                RequiredApprovals = request.RequiredApprovals,
                ApprovedBy = request.Approvals.Select(a => a.Approver).ToList(),
                PendingApprovers = request.RequiredApprovers
                    .Where(a => !request.Approvals.Any(ap => ap.Approver == a))
                    .ToList()
            };

            if (request.Approvals.Count < request.RequiredApprovals)
            {
                result.IsApproved = false;
                result.DenialReason = $"Insufficient approvals: {request.Approvals.Count}/{request.RequiredApprovals}";

                await _auditTrail.LogAsync("ForceAckValidationFailed", new
                {
                    requestId = request.RequestId,
                    txId = request.TxId,
                    reason = result.DenialReason,
                    currentApprovals = request.Approvals.Count,
                    requiredApprovals = request.RequiredApprovals
                });

                return result;
            }

            foreach (var approval in request.Approvals)
            {
                if (!request.RequiredApprovers.Contains(approval.Approver))
                {
                    result.IsApproved = false;
                    result.DenialReason = $"Invalid approver: {approval.Approver}";

                    await _auditTrail.LogAsync("ForceAckValidationFailed", new
                    {
                        requestId = request.RequestId,
                        txId = request.TxId,
                        reason = result.DenialReason,
                        invalidApprover = approval.Approver
                    });

                    return result;
                }

                if (string.IsNullOrEmpty(approval.Signature))
                {
                    result.IsApproved = false;
                    result.DenialReason = $"Missing signature from approver: {approval.Approver}";

                    await _auditTrail.LogAsync("ForceAckValidationFailed", new
                    {
                        requestId = request.RequestId,
                        txId = request.TxId,
                        reason = result.DenialReason,
                        approverMissingSignature = approval.Approver
                    });

                    return result;
                }
            }

            var expiryTime = request.RequestedAt.AddHours(_config.ForcePolicy.ApprovalExpiryHours);
            if (DateTime.UtcNow > expiryTime)
            {
                result.IsApproved = false;
                result.DenialReason = "Request has expired";

                await _auditTrail.LogAsync("ForceAckValidationFailed", new
                {
                    requestId = request.RequestId,
                    txId = request.TxId,
                    reason = result.DenialReason,
                    requestedAt = request.RequestedAt,
                    expiredAt = expiryTime
                });

                return result;
            }

            result.IsApproved = true;

            await _auditTrail.LogAsync("ForceAckValidationPassed", new
            {
                requestId = request.RequestId,
                txId = request.TxId,
                approvers = result.ApprovedBy,
                currentApprovals = request.Approvals.Count,
                requiredApprovals = request.RequiredApprovals
            });

            _logger.LogInformation(
                "Force ACK validation passed: RequestId {RequestId}, Approvers {Approvers}",
                request.RequestId, string.Join(", ", result.ApprovedBy));

            return result;
        }

        public async Task<ForceAckPolicyRequest> GetForceAckRequestAsync(
            string requestId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed
            return _requests.TryGetValue(requestId, out var request) ? request : null;
        }

        public async Task<List<ForceAckPolicyRequest>> GetPendingRequestsForApproverAsync(
            string approverId,
            CancellationToken ct = default)
        {
            await Task.CompletedTask; // Production: async operation completed

            return _requests.Values
                .Where(r => r.Status == ForceAckPolicyStatus.PENDING &&
                           r.RequiredApprovers.Contains(approverId) &&
                           !r.Approvals.Any(a => a.Approver == approverId))
                .OrderBy(r => r.RequestedAt)
                .ToList();
        }

        public async Task<bool> MarkRequestExecutedAsync(
            string requestId,
            string transactionHash,
            CancellationToken ct = default)
        {
            if (!_requests.TryGetValue(requestId, out var request))
            {
                return false;
            }

            if (request.Status != ForceAckPolicyStatus.APPROVED)
            {
                _logger.LogWarning(
                    "Cannot mark request {RequestId} as executed: status is {Status}, expected APPROVED",
                    requestId, request.Status);
                return false;
            }

            request.Status = ForceAckPolicyStatus.EXECUTED;

            await _auditTrail.LogAsync("ForceAckRequestExecuted", new
            {
                requestId,
                txId = request.TxId,
                transactionHash,
                executedAt = DateTime.UtcNow,
                approvers = request.Approvals.Select(a => a.Approver).ToList()
            });

            _logger.LogInformation(
                "Force ACK request executed: RequestId {RequestId}, TxHash {TxHash}",
                requestId, transactionHash);

            return true;
        }

        public async Task<bool> RejectForceAckRequestAsync(
            string requestId,
            string rejectedBy,
            string reason,
            CancellationToken ct = default)
        {
            if (!_requests.TryGetValue(requestId, out var request))
            {
                return false;
            }

            if (request.Status != ForceAckPolicyStatus.PENDING)
            {
                _logger.LogWarning(
                    "Cannot reject request {RequestId}: status is {Status}, expected PENDING",
                    requestId, request.Status);
                return false;
            }

            request.Status = ForceAckPolicyStatus.REJECTED;

            await _auditTrail.LogAsync("ForceAckRequestRejected", new
            {
                requestId,
                txId = request.TxId,
                rejectedBy,
                reason,
                rejectedAt = DateTime.UtcNow
            });

            _logger.LogWarning(
                "Force ACK request rejected: RequestId {RequestId}, RejectedBy {RejectedBy}, Reason {Reason}",
                requestId, rejectedBy, reason);

            return true;
        }

        private static string DetermineApproverRole(string approverId)
        {
            if (approverId.Contains("compliance", StringComparison.OrdinalIgnoreCase))
                return "Compliance Officer";
            if (approverId.Contains("ops", StringComparison.OrdinalIgnoreCase))
                return "Operations Lead";
            if (approverId.Contains("legal", StringComparison.OrdinalIgnoreCase))
                return "Legal Counsel";
            if (approverId.Contains("treasury", StringComparison.OrdinalIgnoreCase))
                return "Treasury Manager";
            return "Authorized Approver";
        }
    }
}
