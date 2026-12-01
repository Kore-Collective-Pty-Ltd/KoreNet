using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Events;

namespace KoreNet.Qgm.Entanglement;

/// <summary>
/// Spec §7–§10 — the entanglement fabric. Manages first-class, KoreID-bearing,
/// strongly typed relationships between KoreIDs. "Entanglement" here is an
/// architectural analogy for recorded legitimate relationships — not a claim of
/// quantum mechanics. Complements (does not replace) the HMAC pairing binding in
/// KoreID.Module's KoreIdEntanglementService: that proves two IDs are bound; this
/// models what the binding means, which facets it permits and how it is observed.
/// </summary>
public interface IKoreEntanglementFabric
{
    Task<EntanglementRecord> CreateEntanglementAsync(EntanglementRecord record, string correlationId, CancellationToken ct = default);
    Task<EntanglementRecord?> GetAsync(string entanglementKoreId, CancellationToken ct = default);
    Task<EntanglementRecord?> FindBetweenAsync(string koreIdA, string koreIdB, CancellationToken ct = default);
    Task<IReadOnlyList<EntanglementRecord>> ForKoreIdAsync(string koreId, CancellationToken ct = default);
    Task<bool> RevokeAsync(string entanglementKoreId, string reason, string correlationId, CancellationToken ct = default);
    /// <summary>Spec §43 — mark active entanglements depending on a changed KoreID as
    /// requiring re-attestation. Historical state is preserved, not invalidated.</summary>
    Task<IReadOnlyList<EntanglementRecord>> PropagateTrustChangeAsync(string changedKoreId, string reason, string correlationId, CancellationToken ct = default);
    /// <summary>Spec §10 — record an observation of an entanglement (or a bare subject).</summary>
    Task<ObservationRecord> RecordObservationAsync(ObservationRecord observation, string correlationId, CancellationToken ct = default);
    Task<IReadOnlyList<ObservationRecord>> ObservationsForAsync(string koreId, CancellationToken ct = default);
}

public sealed class KoreEntanglementFabric : IKoreEntanglementFabric
{
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentDictionary<string, EntanglementRecord> _entanglements = new();
    private readonly ConcurrentDictionary<string, List<string>> _byKoreId = new();
    private readonly ConcurrentDictionary<string, List<ObservationRecord>> _observations = new();

    public KoreEntanglementFabric(IKsscpEventSink events) => _events = events;

    /// <summary>Derives a deterministic EntanglementKoreId for a relationship if the
    /// caller did not mint one via KoreIdService.</summary>
    public static string DeriveEntanglementId(string a, string b, EntanglementRelationshipType type, string purpose)
    {
        var ordered = string.CompareOrdinal(a, b) <= 0 ? $"{a}|{b}" : $"{b}|{a}";
        var hash = Convert.ToHexString(SHA256.HashData(
            Encoding.UTF8.GetBytes($"{ordered}|{type}|{purpose}")));
        return $"KID-E-{hash[..16]}";
    }

    public async Task<EntanglementRecord> CreateEntanglementAsync(
        EntanglementRecord record, string correlationId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(record.EntanglementKoreId))
            record = record with
            {
                EntanglementKoreId = DeriveEntanglementId(
                    record.ParentKoreIdA, record.ParentKoreIdB,
                    record.RelationshipType, record.Purpose)
            };
        _entanglements[record.EntanglementKoreId] = record;
        foreach (var kid in new[] { record.ParentKoreIdA, record.ParentKoreIdB })
            _byKoreId.AddOrUpdate(kid,
                _ => new List<string> { record.EntanglementKoreId },
                (_, l) => { lock (l) if (!l.Contains(record.EntanglementKoreId)) l.Add(record.EntanglementKoreId); return l; });

        await Emit(QgmKrptEvents.EntanglementCreated, correlationId,
            ("entanglementKoreId", record.EntanglementKoreId),
            ("a", record.ParentKoreIdA), ("b", record.ParentKoreIdB),
            ("type", record.RelationshipType.ToString()));
        return record;
    }

    public Task<EntanglementRecord?> GetAsync(string entanglementKoreId, CancellationToken ct = default)
        => Task.FromResult(_entanglements.TryGetValue(entanglementKoreId, out var e) ? e : null);

    public Task<EntanglementRecord?> FindBetweenAsync(string koreIdA, string koreIdB, CancellationToken ct = default)
    {
        var match = _entanglements.Values.FirstOrDefault(e =>
            (e.ParentKoreIdA == koreIdA && e.ParentKoreIdB == koreIdB)
            || (e.ParentKoreIdA == koreIdB && e.ParentKoreIdB == koreIdA));
        return Task.FromResult(match);
    }

    public Task<IReadOnlyList<EntanglementRecord>> ForKoreIdAsync(string koreId, CancellationToken ct = default)
    {
        var list = new List<EntanglementRecord>();
        if (_byKoreId.TryGetValue(koreId, out var ids))
            lock (ids)
                foreach (var id in ids)
                    if (_entanglements.TryGetValue(id, out var e))
                        list.Add(e);
        return Task.FromResult<IReadOnlyList<EntanglementRecord>>(list);
    }

    public async Task<bool> RevokeAsync(string entanglementKoreId, string reason, string correlationId, CancellationToken ct = default)
    {
        if (!_entanglements.TryGetValue(entanglementKoreId, out var e))
            return false;
        _entanglements[entanglementKoreId] = e with { CurrentState = EntanglementState.Revoked };
        await Emit(QgmKrptEvents.EntanglementRevoked, correlationId,
            ("entanglementKoreId", entanglementKoreId), ("reason", reason));
        return true;
    }

    public async Task<IReadOnlyList<EntanglementRecord>> PropagateTrustChangeAsync(
        string changedKoreId, string reason, string correlationId, CancellationToken ct = default)
    {
        var affected = new List<EntanglementRecord>();
        foreach (var e in await ForKoreIdAsync(changedKoreId, ct))
        {
            if (e.CurrentState != EntanglementState.Active)
                continue;
            var updated = e with { CurrentState = EntanglementState.RequiresReattestation };
            _entanglements[e.EntanglementKoreId] = updated;
            affected.Add(updated);
            await Emit(QgmKrptEvents.EntanglementChanged, correlationId,
                ("entanglementKoreId", e.EntanglementKoreId),
                ("newState", updated.CurrentState.ToString()), ("reason", reason));
            await Emit(QgmKrptEvents.ConvergenceReattest, correlationId,
                ("entanglementKoreId", e.EntanglementKoreId), ("triggeredBy", changedKoreId));
        }
        return affected;
    }

    public async Task<ObservationRecord> RecordObservationAsync(
        ObservationRecord observation, string correlationId, CancellationToken ct = default)
    {
        _observations.AddOrUpdate(observation.SubjectKoreId,
            _ => new List<ObservationRecord> { observation },
            (_, l) => { lock (l) l.Add(observation); return l; });
        if (observation.EntanglementKoreId is not null)
            _observations.AddOrUpdate(observation.EntanglementKoreId,
                _ => new List<ObservationRecord> { observation },
                (_, l) => { lock (l) l.Add(observation); return l; });

        if (observation.EntanglementKoreId is not null
            && _entanglements.TryGetValue(observation.EntanglementKoreId, out var e))
        {
            _entanglements[observation.EntanglementKoreId] = e with
            {
                FirstObservedAt = e.FirstObservedAt ?? observation.ObservedAt,
                LastObservedAt = observation.ObservedAt
            };
            await Emit(QgmKrptEvents.EntanglementObserved, correlationId,
                ("entanglementKoreId", observation.EntanglementKoreId),
                ("observationKoreId", observation.ObservationKoreId));
        }
        await Emit(QgmKrptEvents.ObservationCompleted, correlationId,
            ("observationKoreId", observation.ObservationKoreId),
            ("subject", observation.SubjectKoreId), ("outcome", observation.Outcome ?? ""));
        return observation;
    }

    public Task<IReadOnlyList<ObservationRecord>> ObservationsForAsync(string koreId, CancellationToken ct = default)
    {
        if (_observations.TryGetValue(koreId, out var l))
            lock (l) return Task.FromResult<IReadOnlyList<ObservationRecord>>(l.ToArray());
        return Task.FromResult<IReadOnlyList<ObservationRecord>>(Array.Empty<ObservationRecord>());
    }

    private ValueTask Emit(string type, string correlationId, params (string Key, string Value)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = type,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Key, a => a.Value)
        });
}
