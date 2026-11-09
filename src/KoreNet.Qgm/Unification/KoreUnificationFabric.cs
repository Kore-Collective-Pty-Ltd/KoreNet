using System.Collections.Concurrent;
using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;
using KoreNet.Qgm.Genesis;
using KoreNet.Qgm.Identity;
using KoreNet.Qgm.Presence;
using KoreNet.Qgm.Truth;

namespace KoreNet.Qgm.Unification;

/// <summary>
/// Spec §31–§32 — unification resolves every authorised representation of a
/// KoreID into one coherent canonical contextual state. The unified state is a
/// PROJECTION of references, hashes and current states — authoritative records
/// remain at their authoritative sources.
/// </summary>
public interface IKoreUnificationFabric
{
    Task<KoreIdUnifiedState> UnifyAsync(string koreId, string correlationId, CancellationToken ct = default);
    Task<KoreIdUnifiedState?> CurrentAsync(string koreId, CancellationToken ct = default);
}

public sealed class KoreUnificationFabric : IKoreUnificationFabric
{
    public const string PolicyVersion = "qgm-infinity-1.0";

    private readonly IKoreIdFacetRegistry _facets;
    private readonly IKoreInformationGenesisFabric _genesis;
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKorePresenceFabric _presence;
    private readonly IBankTruthRoot _bankTruth;
    private readonly IKsscpEventSink _events;
    private readonly ConcurrentDictionary<string, KoreIdUnifiedState> _states = new();

    public KoreUnificationFabric(
        IKoreIdFacetRegistry facets,
        IKoreInformationGenesisFabric genesis,
        IKoreEntanglementFabric entanglements,
        IKorePresenceFabric presence,
        IBankTruthRoot bankTruth,
        IKsscpEventSink events)
    {
        _facets = facets;
        _genesis = genesis;
        _entanglements = entanglements;
        _presence = presence;
        _bankTruth = bankTruth;
        _events = events;
    }

    public async Task<KoreIdUnifiedState> UnifyAsync(string koreId, string correlationId, CancellationToken ct = default)
    {
        await Emit(QgmKrptEvents.UnificationStarted, correlationId, ("koreId", koreId));

        var facets = await _facets.FacetsForAsync(koreId, ct);
        var genesis = await _genesis.ForKoreIdAsync(koreId, ct);
        var entanglements = await _entanglements.ForKoreIdAsync(koreId, ct);
        var observations = await _entanglements.ObservationsForAsync(koreId, ct);
        var presence = await _presence.PresenceForAsync(koreId, ct);
        var truthAssertions = await _bankTruth.AssertionsForAsync(koreId, ct);
        var truthCandidate = await _bankTruth.EvaluateTruthCandidateAsync(koreId, ct);

        var state = new KoreIdUnifiedState
        {
            KoreId = koreId,
            IdentityState = facets.Count > 0
                ? TruthClassification.Corroborated
                : TruthClassification.Unknown,
            PassportState = "policy-enforced",
            GenesisState = genesis.Count > 0 ? $"records:{genesis.Count}" : "none",
            EntanglementState = $"active:{entanglements.Count(e => e.CurrentState == EntanglementState.Active)}"
                + $"/total:{entanglements.Count}",
            AwarenessState = "scope-bounded",
            PresenceState = presence.OrderByDescending(p => p.RecordedAt).FirstOrDefault()?.State,
            ObservationState = $"observations:{observations.Count}",
            AuthorityState = entanglements.Any(e => e.MandateId is not null) ? "mandated" : "unmandated",
            TrustState = entanglements.All(e => e.CurrentState != EntanglementState.RequiresReattestation)
                ? "sound" : "reattestation-required",
            PhysicalTopologyState = entanglements.Any(e => e.PhysicalPath.Count > 0) ? "mapped" : "unmapped",
            LogicalTopologyState = entanglements.Any(e => e.LogicalPath.Count > 0) ? "mapped" : "unmapped",
            MonetaryState = entanglements.Any(e => e.MonetaryPath.Count > 0) ? "mapped" : "unmapped",
            LedgerState = truthAssertions.Any(a => a.View is BankTruthView.CoreLedger or BankTruthView.Common)
                ? "asserted" : "unasserted",
            SettlementState = truthAssertions.Any(a => a.View is BankTruthView.Settlement)
                ? "asserted" : "unasserted",
            RiskState = truthCandidate.Contradictions.Count > 0 ? "contradiction" : "nominal",
            EvidenceState = truthCandidate.IsCandidate ? "bank-truth-candidate" : "accumulating",
            SourcePointers = new Dictionary<string, string>
            {
                ["facets"] = $"{facets.Count}",
                ["genesis"] = genesis.LastOrDefault()?.GenesisId ?? "none",
                ["entanglements"] = $"{entanglements.Count}",
                ["bankTruthAssertions"] = $"{truthAssertions.Count}"
            },
            LastUnifiedAt = DateTimeOffset.UtcNow,
            PolicyVersion = PolicyVersion
        };

        _states[koreId] = state;
        await Emit(QgmKrptEvents.UnificationCompleted, correlationId,
            ("koreId", koreId), ("identityState", state.IdentityState.ToString()));
        return state;
    }

    public Task<KoreIdUnifiedState?> CurrentAsync(string koreId, CancellationToken ct = default)
        => Task.FromResult(_states.TryGetValue(koreId, out var s) ? s : null);

    private ValueTask Emit(string type, string correlationId, params (string Key, string Value)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = type,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Key, a => a.Value)
        });
}
