using System.Collections.Concurrent;
using KorePaymentMirror.Module.Models;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// In-memory tranche repository used for dry-run, CI, and single-process development
/// only. NOT production-grade.
///
/// Concurrency caveats:
/// - <see cref="ConcurrentDictionary{TKey,TValue}"/> makes individual get/put atomic,
///   but this repository does NOT serialize read-modify-write sequences at the
///   service layer (e.g. two concurrent <c>RedeemForFiatAsync</c> calls for the same
///   UETR can both pass the bounds check in <see cref="KorePaymentMirrorService"/>
///   and both decrement <c>Outstanding</c>). The on-chain contract's
///   <c>nonReentrant</c> guard and <c>amount &lt;= t.outstanding</c> require serve
///   as the authoritative backstop in v1, which operates under a single-orchestrator
///   design (only one LICK-signing identity drives mutations).
/// - Not persistent: state is lost on pod restart. v1 deployments rely on
///   reconciliation against KoreChain to rehydrate tranche state (tracked as v2 in
///   the <c>TrancheReconciler</c> follow-up).
///
/// v2 follow-up (separate PR): replace with <c>PostgresTrancheRepository</c> backed
/// by Azure PostgreSQL Flexible Server per the KoreNet "Fabric DB + DB per module"
/// pattern (<c>korenet_paymentmirror</c> database), with a unique index on
/// <c>(uetr, version)</c> and optimistic concurrency on every mutation so the
/// service-layer TOCTOU window closes at the DB tier rather than depending on the
/// single-orchestrator invariant.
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
