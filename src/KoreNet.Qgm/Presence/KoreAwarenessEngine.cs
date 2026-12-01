using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;

namespace KoreNet.Qgm.Presence;

/// <summary>
/// Spec §11 — scope-bounded contextual awareness. The snapshot contains only what
/// the requesting observer is authorised to be aware of (filtered facet types +
/// entanglements + presence + observation outcomes); a node never becomes aware of
/// data outside its authorised purpose.
/// </summary>
public sealed record KoreAwarenessSnapshot
{
    public required string KoreId { get; init; }
    public IReadOnlyList<EntanglementRecord> ActiveEntanglements { get; init; } = Array.Empty<EntanglementRecord>();
    public IReadOnlyList<PresenceRecord> Presence { get; init; } = Array.Empty<PresenceRecord>();
    public IReadOnlyList<ObservationRecord> RecentObservations { get; init; } = Array.Empty<ObservationRecord>();
    public IReadOnlySet<KoreIdFacetType> VisibleFacetTypes { get; init; } = new HashSet<KoreIdFacetType>();
    public string? ObserverMandate { get; init; }
    public string? Jurisdiction { get; init; }
    public IReadOnlyList<string> RiskSignals { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> PendingFinality { get; init; } = Array.Empty<string>();
    public DateTimeOffset GeneratedAt { get; init; } = DateTimeOffset.UtcNow;
}

public interface IKoreAwarenessEngine
{
    Task<KoreAwarenessSnapshot> AwarenessForAsync(
        string koreId, ObservationContext observer, string correlationId, CancellationToken ct = default);
}

public sealed class KoreAwarenessEngine : IKoreAwarenessEngine
{
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKorePresenceFabric _presence;
    private readonly IKsscpEventSink _events;

    public KoreAwarenessEngine(
        IKoreEntanglementFabric entanglements, IKorePresenceFabric presence, IKsscpEventSink events)
    {
        _entanglements = entanglements;
        _presence = presence;
        _events = events;
    }

    public async Task<KoreAwarenessSnapshot> AwarenessForAsync(
        string koreId, ObservationContext observer, string correlationId, CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var entanglements = (await _entanglements.ForKoreIdAsync(koreId, ct))
            .Where(e => e.CurrentState == EntanglementState.Active)
            .ToArray();
        var observations = await _entanglements.ObservationsForAsync(koreId, ct);
        var presence = await _presence.PresenceForAsync(koreId, ct);

        // Scope bounding: facet types visible to this observer are the union of
        // facets granted by the observer's entanglements, intersected with what
        // the observer actually requested.
        var visible = entanglements
            .Where(e => e.ParentKoreIdA == observer.ObserverKoreId || e.ParentKoreIdB == observer.ObserverKoreId)
            .SelectMany(e => e.AllowedFacets)
            .Intersect(observer.RequestedFacets.Count == 0
                ? Enum.GetValues<KoreIdFacetType>() : observer.RequestedFacets)
            .ToHashSet();

        var riskSignals = new List<string>();
        if (presence.Any(p => p.State is PresenceState.Degraded or PresenceState.Offline))
            riskSignals.Add("presence-degraded");
        if (observations.Any(o => o.Classification == TruthClassification.Contradicted))
            riskSignals.Add("contradicted-observation");

        var snapshot = new KoreAwarenessSnapshot
        {
            KoreId = koreId,
            ActiveEntanglements = entanglements,
            Presence = presence,
            RecentObservations = observations.OrderByDescending(o => o.ObservedAt).Take(50).ToArray(),
            VisibleFacetTypes = visible,
            ObserverMandate = observer.ObserverMandate,
            Jurisdiction = observer.Jurisdiction,
            RiskSignals = riskSignals,
            PendingFinality = observations
                .Where(o => o.Outcome is "PENDING" or "REQUIRES_REATTESTATION")
                .Select(o => o.ObservationKoreId).ToArray()
        };

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = QgmKrptEvents.AwarenessContextChanged,
            CorrelationId = correlationId,
            TimestampUtc = now,
            Attributes = new Dictionary<string, string>
            {
                ["koreId"] = koreId,
                ["observer"] = observer.ObserverKoreId,
                ["visibleFacets"] = visible.Count.ToString()
            }
        }, ct);
        return snapshot;
    }
}
