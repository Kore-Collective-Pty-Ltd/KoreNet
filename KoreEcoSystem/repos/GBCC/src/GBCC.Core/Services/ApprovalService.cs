using System.Collections.Concurrent;
using GBCC.Core.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.Core.Services;

/// <summary>Quorum-based approval engine for operational actions.</summary>
public sealed class ApprovalService : IDisposable
{
    private readonly ConcurrentDictionary<string, ApprovalRequest> _requests = new();
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _requestLocks = new();
    private readonly ILogger<ApprovalService> _logger;

    public ApprovalService(ILogger<ApprovalService> logger) => _logger = logger;

    public ApprovalRequest CreateRequest(string requestType, string requestedBy, string description, int requiredApprovals = 2)
    {
        var request = new ApprovalRequest
        {
            RequestId = Guid.NewGuid().ToString("N"),
            RequestType = requestType,
            RequestedBy = requestedBy,
            Description = description,
            RequiredApprovals = requiredApprovals,
            Status = "PendingApproval"
        };
        _requests[request.RequestId] = request;
        _logger.LogInformation("Approval request {RequestId} created by {RequestedBy}: {Type}", request.RequestId, requestedBy, requestType);
        return request;
    }

    public ApprovalRequest Approve(string requestId, string approver)
    {
        var sem = _requestLocks.GetOrAdd(requestId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_requests.TryGetValue(requestId, out var request))
                throw new InvalidOperationException($"Request {requestId} not found");
            if (request.Status != "PendingApproval")
                throw new InvalidOperationException($"Request {requestId} is not pending approval");
            if (string.Equals(request.RequestedBy, approver, StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Self-approval is not permitted");
            if (request.Approvers.Contains(approver, StringComparer.OrdinalIgnoreCase))
                throw new InvalidOperationException($"{approver} has already approved this request");

            var newApprovals = request.CurrentApprovals + 1;
            var isComplete = newApprovals >= request.RequiredApprovals;
            var updated = request with
            {
                CurrentApprovals = newApprovals,
                Approvers = new List<string>(request.Approvers) { approver },
                Status = isComplete ? "Approved" : "PendingApproval"
            };
            _requests[requestId] = updated;
            _logger.LogInformation("Request {RequestId} approved by {Approver}. Status: {Status}", requestId, approver, updated.Status);
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public ApprovalRequest Reject(string requestId, string rejectedBy, string reason)
    {
        var sem = _requestLocks.GetOrAdd(requestId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_requests.TryGetValue(requestId, out var request))
                throw new InvalidOperationException($"Request {requestId} not found");
            if (request.Status != "PendingApproval")
                throw new InvalidOperationException($"Request {requestId} is not pending approval");
            var updated = request with { Status = "Rejected" };
            _requests[requestId] = updated;
            _logger.LogWarning("Request {RequestId} rejected by {RejectedBy}: {Reason}", requestId, rejectedBy, reason);
            return updated;
        }
        finally
        {
            sem.Release();
        }
    }

    public IReadOnlyList<ApprovalRequest> GetPending() => _requests.Values.Where(r => r.Status == "PendingApproval").ToList();

    public void Dispose()
    {
        foreach (var sem in _requestLocks.Values)
            sem.Dispose();
        _requestLocks.Clear();
    }
}
