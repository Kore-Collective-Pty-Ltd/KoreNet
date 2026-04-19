using System.Collections.Concurrent;
using KorePaymentMirror.Module.Models;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// In-memory tranche repository used when Azure PostgreSQL is not configured.
/// v2 follow-up: add an EF Core + Azure PostgreSQL Flexible Server backing per the
/// KoreNet "Fabric DB + DB per module" pattern (korenet_paymentmirror database).
/// </summary>
public class InMemoryTrancheRepository : ITrancheRepository
{
    private readonly ConcurrentDictionary<string, Tranche> _tranches = new(StringComparer.OrdinalIgnoreCase);

    public Task UpsertAsync(Tranche tranche, CancellationToken ct = default)
    {
        _tranches[tranche.Uetr] = tranche;
        return Task.CompletedTask;
    }

    public Task<Tranche?> GetAsync(string uetr, CancellationToken ct = default)
    {
        _tranches.TryGetValue(uetr, out var t);
        return Task.FromResult(t);
    }

    public Task<IReadOnlyList<Tranche>> ListAsync(TrancheStatus? status, int limit, CancellationToken ct = default)
    {
        IEnumerable<Tranche> q = _tranches.Values;
        if (status.HasValue) q = q.Where(t => t.Status == status.Value);
        var list = q.OrderByDescending(t => t.MintedAt).Take(limit).ToList();
        return Task.FromResult<IReadOnlyList<Tranche>>(list);
    }
}
