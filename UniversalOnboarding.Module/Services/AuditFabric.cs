using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Master Quantum Sovereign Global Audit fabric (§57). Append-only,
/// hash-chained per onboarding_id — no unaudited privileged changes.
/// </summary>
public class AuditFabric
{
    private readonly OnboardingDbContext _db;
    private readonly DsmHasher _hasher;

    public AuditFabric(OnboardingDbContext db, DsmHasher hasher)
    {
        _db = db;
        _hasher = hasher;
    }

    public async Task<AuditEventEntity> LogAsync(
        string action,
        string actor,
        string correlationId,
        string? onboardingId = null,
        string? tenantId = null,
        string? entityRef = null,
        string? previousState = null,
        string? newState = null,
        string? actorRole = null,
        Guid? dsmId = null,
        string? dsmVersion = null,
        string? dsmHash = null,
        Guid? osmId = null,
        string? detailJson = null,
        string source = "api",
        CancellationToken ct = default)
    {
        var previous = await _db.AuditEvents
            .Where(e => e.OnboardingId == (onboardingId ?? string.Empty))
            .OrderByDescending(e => e.Id)
            .Select(e => e.EventHash)
            .FirstOrDefaultAsync(ct) ?? string.Empty;

        var evt = new AuditEventEntity
        {
            Actor = actor,
            ActorRole = actorRole ?? string.Empty,
            OnboardingId = onboardingId ?? string.Empty,
            TenantId = tenantId ?? string.Empty,
            EntityRef = entityRef ?? string.Empty,
            Action = action,
            PreviousState = previousState ?? string.Empty,
            NewState = newState ?? string.Empty,
            Source = source,
            CorrelationId = correlationId,
            DsmId = dsmId,
            DsmVersion = dsmVersion ?? string.Empty,
            DsmHash = dsmHash ?? string.Empty,
            OsmId = osmId,
            DetailJson = detailJson ?? "{}",
            PreviousEventHash = previous
        };

        evt.EventHash = _hasher.HashObject(new
        {
            evt.OccurredAt, evt.Actor, evt.Action, evt.OnboardingId, evt.CorrelationId,
            evt.PreviousState, evt.NewState, evt.DsmHash, evt.PreviousEventHash
        });

        _db.AuditEvents.Add(evt);

        // §51: canonical lifecycle actions also land in the outbox in the same
        // transaction — drained to Service Bus by the publisher adapter.
        if (LifecycleEvents.All.Contains(action))
            _db.LifecycleEvents.Add(LifecycleEvents.ToOutbox(
                action, evt.OnboardingId, evt.TenantId, correlationId, evt.DetailJson));

        return evt;
    }
}
