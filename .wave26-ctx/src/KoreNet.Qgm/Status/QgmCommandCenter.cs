using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Genesis;
using KoreNet.Qgm.Identity;
using KoreNet.Qgm.Passport;
using KoreNet.Qgm.Presence;
using KoreNet.Qgm.Truth;

namespace KoreNet.Qgm.Status;

/// <summary>Spec §73 — one command-center projection for a KoreID.</summary>
public sealed record QgmKoreIdView
{
    public required string KoreId { get; init; }
    public IReadOnlyList<KoreIdFacet> Facets { get; init; } = Array.Empty<KoreIdFacet>();
    public IReadOnlyList<EntanglementRecord> Entanglements { get; init; } = Array.Empty<EntanglementRecord>();
    public IReadOnlyList<PresenceRecord> Presence { get; init; } = Array.Empty<PresenceRecord>();
    public IReadOnlyList<ObservationContext> Observers { get; init; } = Array.Empty<ObservationContext>();
    public IReadOnlyList<ObservationRecord> Observations { get; init; } = Array.Empty<ObservationRecord>();
    public IReadOnlyList<GenesisRecord> Genesis { get; init; } = Array.Empty<GenesisRecord>();
    public IReadOnlyList<BankTruthAssertion> BankTruth { get; init; } = Array.Empty<BankTruthAssertion>();
    public IReadOnlyList<KorePassportDisclosureDecision> AccessDecisions { get; init; } =
        Array.Empty<KorePassportDisclosureDecision>();
    public KoreIdUnifiedState? UnifiedState { get; init; }
    public KoreConvergenceCertificate? LastConvergence { get; init; }
    public IReadOnlyList<CognitiveAssessment> Cognitive { get; init; } = Array.Empty<CognitiveAssessment>();
}

/// <summary>
/// Spec §73 — read model feeding the Sovereign Command Center's QGM panels
/// (KoreID, KorePassport, entanglement, presence, observation, genesis,
/// unification, convergence, cognitive, bank truth). Read-only projection — the
/// command center never mutates through this surface.
/// </summary>
public interface IQgmCommandCenter
{
    Task<QgmKoreIdView> ViewAsync(string koreId, CancellationToken ct = default);
}

public sealed class QgmCommandCenter : IQgmCommandCenter
{
    private readonly IKoreIdFacetRegistry _facets;
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKorePresenceFabric _presence;
    private readonly IKoreObservabilityFabric _observability;
    private readonly IKoreInformationGenesisFabric _genesis;
    private readonly IBankTruthRoot _bankTruth;
    private readonly IKorePassportPolicyEngine _passport;
    private readonly Unification.IKoreUnificationFabric _unification;
    private readonly Cognitive.IKoreCognitiveFeedbackFabric _cognitive;

    public QgmCommandCenter(
        IKoreIdFacetRegistry facets,
        IKoreEntanglementFabric entanglements,
        IKorePresenceFabric presence,
        IKoreObservabilityFabric observability,
        IKoreInformationGenesisFabric genesis,
        IBankTruthRoot bankTruth,
        IKorePassportPolicyEngine passport,
        Unification.IKoreUnificationFabric unification,
        Cognitive.IKoreCognitiveFeedbackFabric cognitive)
    {
        _facets = facets;
        _entanglements = entanglements;
        _presence = presence;
        _observability = observability;
        _genesis = genesis;
        _bankTruth = bankTruth;
        _passport = passport;
        _unification = unification;
        _cognitive = cognitive;
    }

    public async Task<QgmKoreIdView> ViewAsync(string koreId, CancellationToken ct = default)
    {
        var ent = await _entanglements.ForKoreIdAsync(koreId, ct);
        return new QgmKoreIdView
        {
            KoreId = koreId,
            Facets = await _facets.FacetsForAsync(koreId, ct),
            Entanglements = ent,
            Presence = await _presence.PresenceForAsync(koreId, ct),
            Observers = await _observability.ObserversOfAsync(koreId, ct),
            Observations = await _observability.ObservationHistoryAsync(koreId, ct),
            Genesis = await _genesis.ForKoreIdAsync(koreId, ct),
            BankTruth = await _bankTruth.AssertionsForAsync(koreId, ct),
            AccessDecisions = _passport.AccessEvidence
                .Where(d => d.SubjectKoreId == koreId).ToArray(),
            UnifiedState = await _unification.CurrentAsync(koreId, ct),
            Cognitive = _cognitive.AssessmentsFor(koreId)
        };
    }
}
