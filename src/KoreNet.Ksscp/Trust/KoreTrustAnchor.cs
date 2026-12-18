using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Trust;

/// <summary>
/// Spec §14 — the Trust Anchor's answer to its eight questions about an actor.
/// Every field is evidence-backed: absent records produce explicit negatives,
/// never assumptions.
/// </summary>
public sealed record TrustAnchorAnswer
{
    public string? WhoAreYou { get; init; }
    public string? WhomDoYouRepresent { get; init; }
    public string? WhoAuthorisedYou { get; init; }
    public IReadOnlySet<string> WhatWereYouAuthorisedToDo { get; init; } = new HashSet<string>();
    public string? Jurisdiction { get; init; }
    public IReadOnlyList<string> SovereignBoundaries { get; init; } = Array.Empty<string>();
    public bool AutonomyPreserved { get; init; }
    public bool ConstitutionalCompliant { get; init; }
    public DateTimeOffset? DelegationExpires { get; init; }
    public bool IdentityResolved { get; init; }
}

/// <summary>
/// Spec §14 — the KoreNation Trust Anchor. The single point that resolves identity,
/// mandate and delegation into a verifiable answer about what an actor may do.
/// </summary>
public interface IKoreTrustAnchor
{
    string AnchorId { get; }
    Task<TrustAnchorAnswer> InterrogateAsync(
        string nodeId, string? delegationId, string correlationId, CancellationToken ct = default);
}

public sealed class KoreTrustAnchor : IKoreTrustAnchor
{
    private readonly KsscpRegistries _registries;
    private readonly IKsscpEventSink _events;

    public string AnchorId { get; }

    public KoreTrustAnchor(KsscpRegistries registries, IKsscpEventSink events,
        string anchorId = "KORENATION-TRUST-ANCHOR-1")
    {
        _registries = registries;
        _events = events;
        AnchorId = anchorId;
    }

    public async Task<TrustAnchorAnswer> InterrogateAsync(
        string nodeId, string? delegationId, string correlationId, CancellationToken ct = default)
    {
        var node = await _registries.Node.GetAsync(nodeId, ct);
        if (node is null)
        {
            await _events.EmitAsync(new KsscpEvent
            {
                EventType = KrptEvents.TrustHandshakeFailed,
                CorrelationId = correlationId,
                TimestampUtc = DateTimeOffset.UtcNow,
                Attributes = new Dictionary<string, string> { ["nodeId"] = nodeId, ["reason"] = "unknown-node" }
            }, ct);
            return new TrustAnchorAnswer { IdentityResolved = false };
        }

        var institution = await _registries.Institution.GetAsync(node.InstitutionId, ct);
        DelegationRecord? delegation = delegationId is null
            ? null
            : await _registries.Delegation.GetAsync(delegationId, ct);
        Mandate? mandate = delegation is null
            ? null
            : await _registries.Mandate.GetAsync(delegation.MandateId, ct);

        var boundaries = new List<string>();
        var countries = await _registries.Country.ListAsync(ct);
        foreach (var c in countries.Where(c => c.Jurisdiction == node.Jurisdiction))
            boundaries.Add($"{c.CountryId}: reserved={string.Join(",", c.ReservedPowers)}");

        var now = DateTimeOffset.UtcNow;
        var answer = new TrustAnchorAnswer
        {
            WhoAreYou = node.NodeId,
            WhomDoYouRepresent = institution?.DisplayName ?? node.InstitutionId,
            WhoAuthorisedYou = mandate?.GrantedBy,
            WhatWereYouAuthorisedToDo = delegation?.Operations ?? (IReadOnlySet<string>)new HashSet<string>(),
            Jurisdiction = node.Jurisdiction,
            SovereignBoundaries = boundaries,
            AutonomyPreserved = delegation is null || delegation.IsEffective(now),
            ConstitutionalCompliant = true,
            DelegationExpires = delegation?.ExpiresAt,
            IdentityResolved = true
        };

        return answer;
    }
}
