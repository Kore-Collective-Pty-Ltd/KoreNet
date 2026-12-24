using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;

namespace KoreNet.Qgm.Convergence;

/// <summary>Spec §75 — impact surface of a change to one KoreID.</summary>
public sealed record KoreImpactReport
{
    public required string ChangedKoreId { get; init; }
    public IReadOnlyList<EntanglementRecord> AffectedEntanglements { get; init; } = Array.Empty<EntanglementRecord>();
    public IReadOnlyList<string> AffectedKoreIds { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> AffectedMandates { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> AffectedDelegations { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> AffectedNodes { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> RequiringReattestation { get; init; } = Array.Empty<string>();
}

/// <summary>
/// Spec §43 / §75 — given a material change to a KoreID (e.g. certificate revoked),
/// resolves which entanglements, KoreIDs, mandates and nodes are affected, and
/// propagates the trust change: affected entanglements move to
/// RequiresReattestation. Historical truth is never invalidated — the change is
/// recorded as a new event on top of preserved history.
/// </summary>
public interface IKoreImpactResolver
{
    Task<KoreImpactReport> ResolveAsync(string changedKoreId, string reason, string correlationId, CancellationToken ct = default);
}

public sealed class KoreImpactResolver : IKoreImpactResolver
{
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKsscpEventSink _events;

    public KoreImpactResolver(IKoreEntanglementFabric entanglements, IKsscpEventSink events)
    {
        _entanglements = entanglements;
        _events = events;
    }

    public async Task<KoreImpactReport> ResolveAsync(
        string changedKoreId, string reason, string correlationId, CancellationToken ct = default)
    {
        var affected = await _entanglements.PropagateTrustChangeAsync(changedKoreId, reason, correlationId, ct);
        var entangledIds = affected
            .SelectMany(e => new[] { e.ParentKoreIdA, e.ParentKoreIdB })
            .Where(id => id != changedKoreId)
            .Distinct().ToArray();

        var report = new KoreImpactReport
        {
            ChangedKoreId = changedKoreId,
            AffectedEntanglements = affected,
            AffectedKoreIds = entangledIds,
            AffectedMandates = affected.Select(e => e.MandateId).Where(m => m is not null).Cast<string>().Distinct().ToArray(),
            AffectedDelegations = affected.Select(e => e.DelegationId).Where(d => d is not null).Cast<string>().Distinct().ToArray(),
            AffectedNodes = affected.SelectMany(e => e.PhysicalPath.Concat(e.LogicalPath)).Distinct().ToArray(),
            RequiringReattestation = affected.Select(e => e.EntanglementKoreId).ToArray()
        };

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = QgmKrptEvents.ConvergenceReattest,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["changedKoreId"] = changedKoreId,
                ["affectedEntanglements"] = affected.Count.ToString(),
                ["affectedKoreIds"] = entangledIds.Length.ToString()
            }
        }, ct);
        return report;
    }
}
