using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// §51 lifecycle event outbox — publish, query and drain surface.
/// Rows land in <c>audit.lifecycle_events</c> two ways: transactionally from
/// <see cref="AuditFabric.LogAsync"/> when a canonical action is logged, or
/// explicitly via <see cref="PublishAsync"/>. A Service Bus publisher adapter
/// drains pending rows through <see cref="ClaimBatchAsync"/>.
/// publish_status: pending | published | failed.
/// </summary>
public class LifecycleEventService : IScopedService
{
    /// <summary>Hard upper bound on any single query page or claimed batch.</summary>
    public const int MaxTake = 500;

    public const string StatusPending = "pending";
    public const string StatusPublished = "published";
    public const string StatusFailed = "failed";

    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _audit;

    public LifecycleEventService(OnboardingDbContext db, AuditFabric audit)
    {
        _db = db;
        _audit = audit;
    }

    /// <summary>
    /// Explicitly emit a canonical §51 lifecycle event into the outbox
    /// (publish_status = pending). The event type must be one of
    /// <see cref="LifecycleEvents.All"/> — unknown names fail closed with
    /// <see cref="ArgumentException"/>; correlation ids are mandatory (§57).
    /// </summary>
    public async Task<LifecycleEventEntity> PublishAsync(
        string eventType,
        string onboardingId,
        string tenantId,
        string correlationId,
        JsonObject payload,
        CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(eventType) || !LifecycleEvents.All.Contains(eventType))
            throw new ArgumentException(
                $"unknown lifecycle event type '{eventType}' — must be a canonical §51 name (see api/events/types)",
                nameof(eventType));
        if (string.IsNullOrWhiteSpace(correlationId))
            throw new ArgumentException("correlationId is required", nameof(correlationId));

        var evt = LifecycleEvents.ToOutbox(eventType, onboardingId, tenantId,
            correlationId, payload?.ToJsonString() ?? "{}");
        _db.LifecycleEvents.Add(evt);

        // Non-canonical action name — records the emission without re-entering
        // the outbox (AuditFabric only outboxes canonical names).
        await _audit.LogAsync("LifecycleEventPublished", "system", correlationId,
            onboardingId: onboardingId,
            tenantId: tenantId,
            entityRef: $"lifecycle_events:{eventType}",
            detailJson: JsonSerializer.Serialize(new { eventType }),
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return evt;
    }

    /// <summary>
    /// Composable filtered query over the outbox, newest first, bounded to
    /// <see cref="MaxTake"/>. status matches pending|published|failed
    /// case-insensitively.
    /// </summary>
    public async Task<IReadOnlyList<LifecycleEventEntity>> QueryAsync(
        string? onboardingId = null,
        string? eventType = null,
        string? status = null,
        int take = 100,
        CancellationToken ct = default)
    {
        var q = _db.LifecycleEvents.AsNoTracking().AsQueryable();

        if (!string.IsNullOrWhiteSpace(onboardingId))
            q = q.Where(e => e.OnboardingId == onboardingId);
        if (!string.IsNullOrWhiteSpace(eventType))
            q = q.Where(e => e.EventType == eventType);
        if (!string.IsNullOrWhiteSpace(status))
        {
            var normalized = status.Trim().ToLowerInvariant();
            q = q.Where(e => e.PublishStatus == normalized);
        }

        var limit = take <= 0 ? 100 : Math.Min(take, MaxTake);
        return await q
            .OrderByDescending(e => e.OccurredAt)
            .ThenByDescending(e => e.Id)
            .Take(limit)
            .ToListAsync(ct);
    }

    /// <summary>Single outbox row by identity id.</summary>
    public Task<LifecycleEventEntity?> GetAsync(long id, CancellationToken ct = default)
        => _db.LifecycleEvents.AsNoTracking().FirstOrDefaultAsync(e => e.Id == id, ct);

    /// <summary>Backlog gauge — rows still awaiting drain.</summary>
    public Task<int> PendingCountAsync(CancellationToken ct = default)
        => _db.LifecycleEvents.CountAsync(e => e.PublishStatus == StatusPending, ct);

    /// <summary>The canonical §51 event catalogue (sorted, deterministic).</summary>
    public Task<IReadOnlyList<string>> TypesAsync()
        => Task.FromResult<IReadOnlyList<string>>(
            LifecycleEvents.All.OrderBy(t => t, StringComparer.Ordinal).ToList());

    /// <summary>
    /// Claims the oldest pending batch FIFO (occurred_at, id) and marks it
    /// published — publish_status='published', published_at=utcnow,
    /// attempts incremented. Returns the claimed rows.
    /// </summary>
    /// <remarks>
    /// This is the drain seam a Service Bus adapter calls; it does NOT send.
    /// Expected adapter contract for topic <c>onboarding.lifecycle.v1</c>:
    /// (1) call ClaimBatchAsync to mark-and-read a batch; (2) send each row's
    /// PayloadJson to Service Bus; (3) on send failure, reset the row to
    /// 'pending' for retry or mark 'failed' once attempts is exhausted — the
    /// attempts counter is the poison-message signal. The claim is audited
    /// (LifecycleOutboxClaimed) under an EVT- correlation id.
    /// </remarks>
    public async Task<IReadOnlyList<LifecycleEventEntity>> ClaimBatchAsync(
        int take, string actor, CancellationToken ct = default)
    {
        var limit = take <= 0 ? 100 : Math.Min(take, MaxTake);
        var batch = await _db.LifecycleEvents
            .Where(e => e.PublishStatus == StatusPending)
            .OrderBy(e => e.OccurredAt)
            .ThenBy(e => e.Id)
            .Take(limit)
            .ToListAsync(ct);

        if (batch.Count == 0)
            return batch;

        var now = DateTime.UtcNow;
        foreach (var evt in batch)
        {
            evt.PublishStatus = StatusPublished;
            evt.PublishedAt = now;
            evt.Attempts += 1;
        }

        await _audit.LogAsync("LifecycleOutboxClaimed", actor, $"EVT-{Guid.NewGuid():N}",
            entityRef: "audit.lifecycle_events",
            detailJson: JsonSerializer.Serialize(new
            {
                claimed = batch.Count,
                ids = batch.Select(e => e.Id),
                oldest = batch[0].OccurredAt,
                newest = batch[^1].OccurredAt
            }),
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return batch;
    }

    /// <summary>
    /// Publisher feedback: a claimed event failed transport. Below
    /// <paramref name="maxAttempts"/> the row resets to 'pending' for retry;
    /// at the ceiling it is marked 'failed' (poison-message terminal state).
    /// Returns the resulting status.
    /// </summary>
    public async Task<string> MarkPublishFailedAsync(
        long id, string error, int maxAttempts = 10, CancellationToken ct = default)
    {
        var evt = await _db.LifecycleEvents.FirstOrDefaultAsync(e => e.Id == id, ct)
            ?? throw new KeyNotFoundException($"Lifecycle event '{id}' not found.");
        evt.PublishStatus = evt.Attempts >= maxAttempts ? StatusFailed : StatusPending;
        if (evt.PublishStatus == StatusPending)
            evt.PublishedAt = null;
        await _db.SaveChangesAsync(ct);
        return evt.PublishStatus;
    }

    /// <summary>Count of rows in a terminal 'failed' state (poison backlog).</summary>
    public Task<int> FailedCountAsync(CancellationToken ct = default)
        => _db.LifecycleEvents.CountAsync(e => e.PublishStatus == StatusFailed, ct);
}
