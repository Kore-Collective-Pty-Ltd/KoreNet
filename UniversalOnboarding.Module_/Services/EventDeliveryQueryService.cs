using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>Read surface over the audit.event_deliveries journal (§51/§57).</summary>
public class EventDeliveryQueryService : IScopedService
{
    private readonly OnboardingDbContext _db;

    public EventDeliveryQueryService(OnboardingDbContext db) => _db = db;

    public Task<List<EventDeliveryEntity>> ForEventAsync(long eventId, CancellationToken ct = default)
        => _db.Set<EventDeliveryEntity>().AsNoTracking()
            .Where(d => d.EventId == eventId)
            .OrderBy(d => d.AttemptNo)
            .ToListAsync(ct);

    public Task<List<EventDeliveryEntity>> RecentAsync(int take = 100, CancellationToken ct = default)
        => _db.Set<EventDeliveryEntity>().AsNoTracking()
            .OrderByDescending(d => d.OccurredAt)
            .Take(Math.Clamp(take, 1, 500))
            .ToListAsync(ct);

    public async Task<object> SummaryAsync(CancellationToken ct = default)
    {
        var outcomes = await _db.Set<EventDeliveryEntity>().AsNoTracking()
            .Select(d => d.Outcome).ToListAsync(ct);
        return new
        {
            total = outcomes.Count,
            sent = outcomes.Count(o => o == "SENT"),
            journaled = outcomes.Count(o => o == "JOURNALED"),
            failed = outcomes.Count(o => o == "FAILED")
        };
    }
}
