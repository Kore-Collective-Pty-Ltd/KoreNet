using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;

namespace KoreNet.Ksscp.Finality;

/// <summary>A contradiction between evidence items — blocks finality (spec §46).</summary>
public sealed record EvidenceContradiction
{
    public required string ContradictionId { get; init; }
    public required string KoreId { get; init; }
    public required TruthDimension Dimension { get; init; }
    public required string Detail { get; init; }
    public required IReadOnlyList<string> EvidenceIds { get; init; }
    public DateTimeOffset DetectedAt { get; init; } = DateTimeOffset.UtcNow;
}

public interface IEvidenceContradictionDetector
{
    /// <summary>
    /// Detects contradictions in a KoreId's evidence chain: same dimension asserted
    /// Confirmed by one source and Contradicted by another, or internal (G/H) finality
    /// claims disputed by higher-authority external evidence.
    /// </summary>
    Task<IReadOnlyList<EvidenceContradiction>> DetectAsync(string koreId, CancellationToken ct = default);
}

public sealed class EvidenceContradictionDetector : IEvidenceContradictionDetector
{
    private readonly IFinalityEvidenceGraph _graph;
    private readonly IKsscpEventSink _events;

    public EvidenceContradictionDetector(IFinalityEvidenceGraph graph, IKsscpEventSink events)
    {
        _graph = graph;
        _events = events;
    }

    public async Task<IReadOnlyList<EvidenceContradiction>> DetectAsync(string koreId, CancellationToken ct = default)
    {
        var chain = await _graph.GetChainAsync(koreId, ct);
        var contradictions = new List<EvidenceContradiction>();

        foreach (var group in chain.GroupBy(e => e.Dimension))
        {
            var confirmed = group.Where(e => e.ObservedState == EvidenceObservation.Confirmed).ToArray();
            var contradicted = group.Where(e => e.ObservedState == EvidenceObservation.Contradicted).ToArray();

            if (confirmed.Length > 0 && contradicted.Length > 0)
            {
                contradictions.Add(new EvidenceContradiction
                {
                    ContradictionId = $"CONTRA-{koreId}-{group.Key}",
                    KoreId = koreId,
                    Dimension = group.Key,
                    Detail = $"Dimension {group.Key} has both CONFIRMED and CONTRADICTED evidence — finality is blocked until resolved",
                    EvidenceIds = confirmed.Concat(contradicted).Select(e => e.EvidenceId ?? "?").ToArray()
                });
            }

            // Internal evidence (G/H) claiming confirmation while higher-authority
            // external evidence (A-F) contradicts — the classic "internal says final,
            // external says no" case.
            var internalConfirmed = confirmed.Where(e => !e.IsExternal).ToArray();
            var externalContradicted = contradicted.Where(e => e.IsExternal).ToArray();
            if (internalConfirmed.Length > 0 && externalContradicted.Length > 0)
            {
                contradictions.Add(new EvidenceContradiction
                {
                    ContradictionId = $"CONTRA-AUTH-{koreId}-{group.Key}",
                    KoreId = koreId,
                    Dimension = group.Key,
                    Detail = $"Internal evidence asserts {group.Key} confirmed but authoritative external evidence contradicts — KoreNet evidence cannot invent external financial reality",
                    EvidenceIds = internalConfirmed.Concat(externalContradicted).Select(e => e.EvidenceId ?? "?").ToArray()
                });
            }
        }

        foreach (var c in contradictions)
        {
            await _events.EmitAsync(new KsscpEvent
            {
                EventType = KrptEvents.TruthContradictionDetected,
                CorrelationId = koreId,
                TimestampUtc = DateTimeOffset.UtcNow,
                Attributes = new Dictionary<string, string>
                {
                    ["koreId"] = koreId,
                    ["dimension"] = c.Dimension.ToString(),
                    ["contradictionId"] = c.ContradictionId
                }
            }, ct);
        }

        return contradictions;
    }
}
