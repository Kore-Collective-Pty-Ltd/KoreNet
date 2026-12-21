using KoreNet.Ksscp.Domain;
using KoreNet.Ksscp.Finality;
using KoreNet.Ksscp.Registry;

namespace KoreNet.Ksscp.Status;

/// <summary>One evidence chain's current finality verdict, for the command center.</summary>
public sealed record FinalityStatusRow
{
    public required string KoreId { get; init; }
    public required OmegaFinalityState EligibleState { get; init; }
    public required IReadOnlyList<TruthDimension> MissingDimensions { get; init; }
    public required int Contradictions { get; init; }
    public required int EvidenceCount { get; init; }
}

/// <summary>Aggregated control-plane health — what the command center renders.</summary>
public sealed record KsscpStatusSnapshot
{
    public required DateTimeOffset GeneratedAtUtc { get; init; }
    public required IReadOnlyDictionary<string, int> RegistryCounts { get; init; }
    public required int ActivePairings { get; init; }
    public required int ExpiredOrRevokedPairings { get; init; }
    public required int EffectiveMandates { get; init; }
    public required int EffectiveDelegations { get; init; }
    public required IReadOnlyList<FinalityStatusRow> FinalityStates { get; init; }
}

/// <summary>
/// Spec §54 — the command-center aggregation surface. Reads live registry and
/// evidence-graph state; reports what IS true, never what should be true.
/// </summary>
public interface IKsscpCommandCenter
{
    Task<KsscpStatusSnapshot> SnapshotAsync(CancellationToken ct = default);
}

public sealed class KsscpCommandCenterService : IKsscpCommandCenter
{
    private readonly KsscpRegistries _registries;
    private readonly IFinalityEvidenceGraph _graph;
    private readonly IFinalityConsensusEngine _consensus;

    public KsscpCommandCenterService(
        KsscpRegistries registries,
        IFinalityEvidenceGraph graph,
        IFinalityConsensusEngine consensus)
    {
        _registries = registries;
        _graph = graph;
        _consensus = consensus;
    }

    public async Task<KsscpStatusSnapshot> SnapshotAsync(CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var counts = new Dictionary<string, int>
        {
            ["institutions"] = (await _registries.Institution.ListAsync(ct)).Count,
            ["countries"] = (await _registries.Country.ListAsync(ct)).Count,
            ["kingdoms"] = (await _registries.Kingdom.ListAsync(ct)).Count,
            ["tenants"] = (await _registries.Tenant.ListAsync(ct)).Count,
            ["nodes"] = (await _registries.Node.ListAsync(ct)).Count,
            ["certificates"] = (await _registries.Certificate.ListAsync(ct)).Count,
            ["whitelistEntries"] = (await _registries.Whitelist.ListAsync(ct)).Count,
            ["revocations"] = (await _registries.Revocation.ListAsync(ct)).Count
        };

        var pairings = await _registries.Trust.ListAsync(ct);
        var mandates = await _registries.Mandate.ListAsync(ct);
        var delegations = await _registries.Delegation.ListAsync(ct);

        var koreIds = await _graph.ListKoreIdsAsync(ct);
        var rows = new List<FinalityStatusRow>();
        foreach (var koreId in koreIds.OrderBy(k => k, StringComparer.Ordinal))
        {
            var verdict = await _consensus.EvaluateAsync(koreId, ct);
            var chain = await _graph.GetChainAsync(koreId, ct);
            rows.Add(new FinalityStatusRow
            {
                KoreId = koreId,
                EligibleState = verdict.EligibleState,
                MissingDimensions = verdict.MissingDimensions,
                Contradictions = verdict.Contradictions.Count,
                EvidenceCount = chain.Count
            });
        }

        return new KsscpStatusSnapshot
        {
            GeneratedAtUtc = now,
            RegistryCounts = counts,
            ActivePairings = pairings.Count(p => p.IsEffective(now)),
            ExpiredOrRevokedPairings = pairings.Count(p => !p.IsEffective(now)),
            EffectiveMandates = mandates.Count(m => m.IsEffective(now)),
            EffectiveDelegations = delegations.Count(d => d.IsEffective(now)),
            FinalityStates = rows
        };
    }
}
