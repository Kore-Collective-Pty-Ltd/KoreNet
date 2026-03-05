using System.Collections.Concurrent;
using Portals.Core.Models;
using Microsoft.Extensions.Logging;

namespace Portals.Core.Services;

/// <summary>Institution onboarding: request, review, approve/reject, activate.</summary>
public sealed class OnboardingService
{
    private readonly ConcurrentDictionary<string, OnboardingRequest> _requests = new();
    private readonly ILogger<OnboardingService> _logger;

    public OnboardingService(ILogger<OnboardingService> logger) => _logger = logger;

    public OnboardingRequest Submit(string institutionId, string institutionName, string bicCode,
        string country, IReadOnlyList<string> requestedRails, IReadOnlyList<string> requestedCorridors)
    {
        var request = new OnboardingRequest
        {
            RequestId = $"ONB-{Guid.NewGuid().ToString("N")[..8]}",
            InstitutionId = institutionId,
            InstitutionName = institutionName,
            BicCode = bicCode,
            Country = country,
            RequestedRails = requestedRails,
            RequestedCorridors = requestedCorridors,
            Status = "Submitted"
        };
        _requests[request.RequestId] = request;
        _logger.LogInformation("Onboarding request {RequestId} submitted for {Institution}", request.RequestId, institutionName);
        return request;
    }

    public OnboardingRequest? Approve(string requestId, string reviewedBy)
    {
        if (!_requests.TryGetValue(requestId, out var request)) return null;
        if (request.Status != "Submitted")
            throw new InvalidOperationException($"Request {requestId} is not in Submitted status");
        var updated = request with { Status = "Approved", ReviewedBy = reviewedBy, ReviewedAt = DateTimeOffset.UtcNow };
        _requests[requestId] = updated;
        _logger.LogInformation("Onboarding request {RequestId} approved by {Reviewer}", requestId, reviewedBy);
        return updated;
    }

    public OnboardingRequest? Reject(string requestId, string reviewedBy)
    {
        if (!_requests.TryGetValue(requestId, out var request)) return null;
        var updated = request with { Status = "Rejected", ReviewedBy = reviewedBy, ReviewedAt = DateTimeOffset.UtcNow };
        _requests[requestId] = updated;
        return updated;
    }

    public OnboardingRequest? Get(string requestId) { _requests.TryGetValue(requestId, out var r); return r; }
    public IReadOnlyList<OnboardingRequest> GetPending() => _requests.Values.Where(r => r.Status == "Submitted").ToList();
}
