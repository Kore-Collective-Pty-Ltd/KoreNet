using System.Collections.Concurrent;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;

namespace KoreNet.Platform.Approvals;

/// <summary>Status of an approval request.</summary>
public enum ApprovalStatus
{
    Pending,
    Approved,
    Rejected,
}

/// <summary>A record of a single stage decision.</summary>
public sealed record ApprovalDecision(string Stage, string Actor, bool Approved, string? Reason, DateTimeOffset DecidedUtc);

/// <summary>A multi-stage approval request tracked centrally by the platform.</summary>
public sealed class ApprovalRequest
{
    public string Id { get; init; } = Guid.NewGuid().ToString("D");
    public required string Tool { get; init; }
    public required string CorrelationId { get; init; }
    public string? CausationId { get; init; }
    public string? TenantId { get; init; }
    public required string RequestedBy { get; init; }
    public required string Reason { get; init; }
    public double RiskScore { get; init; }

    /// <summary>Ordered approval stages (e.g. ["risk", "finance", "sovereign"]). Single-stage by default.</summary>
    public IReadOnlyList<string> Stages { get; init; } = new[] { "default" };

    public int CurrentStageIndex { get; private set; }
    public ApprovalStatus Status { get; private set; } = ApprovalStatus.Pending;
    public DateTimeOffset CreatedUtc { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ResolvedUtc { get; private set; }

    private readonly List<ApprovalDecision> _decisions = new();
    public IReadOnlyList<ApprovalDecision> Decisions => _decisions;

    internal string CurrentStage => Stages[Math.Min(CurrentStageIndex, Stages.Count - 1)];

    internal void ApplyApprove(string actor, string? reason, TimeProvider time)
    {
        if (Status != ApprovalStatus.Pending) return;
        _decisions.Add(new ApprovalDecision(CurrentStage, actor, true, reason, time.GetUtcNow()));
        CurrentStageIndex++;
        if (CurrentStageIndex >= Stages.Count)
        {
            Status = ApprovalStatus.Approved;
            ResolvedUtc = time.GetUtcNow();
        }
    }

    internal void ApplyReject(string actor, string? reason, TimeProvider time)
    {
        if (Status != ApprovalStatus.Pending) return;
        _decisions.Add(new ApprovalDecision(CurrentStage, actor, false, reason, time.GetUtcNow()));
        Status = ApprovalStatus.Rejected;
        ResolvedUtc = time.GetUtcNow();
    }
}

/// <summary>
/// Central approval engine supporting pre/post, human, multi-stage, risk-based, and
/// conditional approvals. Emits ApprovalRequested / ApprovalCompleted / ApprovalRejected.
/// </summary>
public interface IApprovalEngine
{
    Task<ApprovalRequest> RequestAsync(ApprovalRequest request, CancellationToken cancellationToken = default);
    Task<ApprovalRequest?> ApproveAsync(string approvalId, string actor, string? reason = null, CancellationToken cancellationToken = default);
    Task<ApprovalRequest?> RejectAsync(string approvalId, string actor, string reason, CancellationToken cancellationToken = default);
    ApprovalRequest? Get(string approvalId);
    IReadOnlyList<ApprovalRequest> List(ApprovalStatus? status = null, int limit = 100);
}

/// <summary>In-memory approval engine.</summary>
public sealed class InMemoryApprovalEngine : IApprovalEngine
{
    private readonly ConcurrentDictionary<string, ApprovalRequest> _requests = new();
    private readonly IEventPublisher _events;
    private readonly TimeProvider _time;

    public InMemoryApprovalEngine(IEventPublisher events, TimeProvider? timeProvider = null)
    {
        _events = events;
        _time = timeProvider ?? TimeProvider.System;
    }

    /// <inheritdoc />
    public async Task<ApprovalRequest> RequestAsync(ApprovalRequest request, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);
        _requests[request.Id] = request;
        await _events.PublishAsync(new ApprovalRequested
        {
            CorrelationId = request.CorrelationId,
            CausationId = request.CausationId,
            TenantId = request.TenantId,
            ApprovalId = request.Id,
            Tool = request.Tool,
            Reason = request.Reason,
        }, cancellationToken).ConfigureAwait(false);
        return request;
    }

    /// <inheritdoc />
    public async Task<ApprovalRequest?> ApproveAsync(string approvalId, string actor, string? reason = null, CancellationToken cancellationToken = default)
    {
        if (!_requests.TryGetValue(approvalId, out var req)) return null;
        lock (req) { req.ApplyApprove(actor, reason, _time); }

        if (req.Status == ApprovalStatus.Approved)
        {
            await _events.PublishAsync(new ApprovalCompleted
            {
                CorrelationId = req.CorrelationId,
                CausationId = req.CausationId,
                TenantId = req.TenantId,
                ApprovalId = req.Id,
                ApprovedBy = actor,
            }, cancellationToken).ConfigureAwait(false);
        }
        return req;
    }

    /// <inheritdoc />
    public async Task<ApprovalRequest?> RejectAsync(string approvalId, string actor, string reason, CancellationToken cancellationToken = default)
    {
        if (!_requests.TryGetValue(approvalId, out var req)) return null;
        lock (req) { req.ApplyReject(actor, reason, _time); }

        await _events.PublishAsync(new ApprovalRejected
        {
            CorrelationId = req.CorrelationId,
            CausationId = req.CausationId,
            TenantId = req.TenantId,
            ApprovalId = req.Id,
            RejectedBy = actor,
            Reason = reason,
        }, cancellationToken).ConfigureAwait(false);
        return req;
    }

    /// <inheritdoc />
    public ApprovalRequest? Get(string approvalId) => _requests.GetValueOrDefault(approvalId);

    /// <inheritdoc />
    public IReadOnlyList<ApprovalRequest> List(ApprovalStatus? status = null, int limit = 100)
    {
        IEnumerable<ApprovalRequest> q = _requests.Values.OrderByDescending(r => r.CreatedUtc);
        if (status is not null) q = q.Where(r => r.Status == status);
        return q.Take(Math.Clamp(limit, 1, 1000)).ToList();
    }
}
