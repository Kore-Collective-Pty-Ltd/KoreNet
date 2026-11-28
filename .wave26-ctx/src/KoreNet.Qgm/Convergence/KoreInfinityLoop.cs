using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;
using KoreNet.Qgm.Genesis;
using KoreNet.Qgm.Presence;
using KoreNet.Qgm.Unification;

namespace KoreNet.Qgm.Convergence;

/// <summary>The result of one bounded pass of the Infinity loop (§42, §86).</summary>
public sealed record InfinityLoopResult
{
    public required string KoreId { get; init; }
    public ObservationRecord? Observation { get; init; }
    public GenesisRecord? Genesis { get; init; }
    public KoreIdUnifiedState? UnifiedState { get; init; }
    public KoreConvergenceCertificate? Certificate { get; init; }
    public IReadOnlyList<string> ReevaluateKoreIds { get; init; } = Array.Empty<string>();
    /// <summary>Adaptive actions taken inside authorised bounds (§76).</summary>
    public IReadOnlyList<string> AdaptiveActions { get; init; } = Array.Empty<string>();
}

/// <summary>
/// Spec §42 / §86 — the canonical recursive Infinity loop:
/// PRESENCE → OBSERVATION → AWARENESS → ENTANGLEMENT DISCOVERY → GENESIS →
/// UNIFICATION → CONVERGENCE → COGNITIVE ANALYSIS → POLICY CHECK → ADAPTIVE ACTION
/// → new observation. One call performs one bounded pass; entangled KoreIDs
/// needing re-evaluation are returned for the scheduler (never recursed into
/// synchronously — §81 forbids full-graph synchronous traversal).
/// Self-healing is bounded to re-observation, re-attestation requests and presence
/// refresh — never ledger writes or authority invention (§76).
/// </summary>
public interface IKoreInfinityLoop
{
    Task<InfinityLoopResult> RunPassAsync(
        ObservationRecord observation, string correlationId, CancellationToken ct = default);
}

public sealed class KoreInfinityLoop : IKoreInfinityLoop
{
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKorePresenceFabric _presence;
    private readonly IKoreInformationGenesisFabric _genesis;
    private readonly IKoreUnificationFabric _unification;
    private readonly IKoreConvergenceEngine _convergence;
    private readonly IKoreImpactResolver _impact;
    private readonly IKsscpEventSink _events;

    public KoreInfinityLoop(
        IKoreEntanglementFabric entanglements,
        IKorePresenceFabric presence,
        IKoreInformationGenesisFabric genesis,
        IKoreUnificationFabric unification,
        IKoreConvergenceEngine convergence,
        IKoreImpactResolver impact,
        IKsscpEventSink events)
    {
        _entanglements = entanglements;
        _presence = presence;
        _genesis = genesis;
        _unification = unification;
        _convergence = convergence;
        _impact = impact;
        _events = events;
    }

    public async Task<InfinityLoopResult> RunPassAsync(
        ObservationRecord observation, string correlationId, CancellationToken ct = default)
    {
        var actions = new List<string>();

        // PRESENCE — the observer is present; heartbeat refreshes representation.
        await _presence.HeartbeatAsync(observation.ObserverKoreId, PresenceKind.Node, correlationId, ct);

        // OBSERVATION — persist as an observation event (append-only).
        var recorded = await _entanglements.RecordObservationAsync(observation, correlationId, ct);

        // INFORMATION GENESIS — the observation itself becomes provenance (§57).
        var genesis = await _genesis.CreateGenesisAsync(
            observation.SubjectKoreId,
            observation.ObserverKoreId,
            observation.Context?.ObserverType.ToString() ?? "unknown",
            observation.Context?.Node ?? "unknown-node",
            observation.ObserverKoreId,
            observation.EvidenceHash ?? $"obs|{observation.ObservationKoreId}|{observation.Outcome}",
            correlationId,
            mandateId: observation.MandateId,
            jurisdiction: observation.Jurisdiction,
            evidenceRefs: new[] { observation.ObservationKoreId },
            ct: ct);

        // UNIFICATION — resolve coherent state.
        var unified = await _unification.UnifyAsync(observation.SubjectKoreId, correlationId, ct);

        // CONVERGENCE — do independent states agree?
        var cert = await _convergence.EvaluateAsync(observation.SubjectKoreId, correlationId, ct);

        // POLICY CHECK + ADAPTIVE ACTION — inside authorised bounds only (§76).
        var reevaluate = new List<string>();
        switch (cert.ConvergenceState)
        {
            case ConvergenceState.Contradicted:
            case ConvergenceState.Divergent:
                actions.Add("raise-anomaly");
                actions.Add("request-reobservation");
                break;
            case ConvergenceState.RequiresReattestation:
                actions.Add("request-reattestation");
                break;
            case ConvergenceState.RequiresReobservation:
                actions.Add("request-reobservation");
                break;
        }

        // RE-EVALUATE ENTANGLED KOREIDs — if the subject's trust posture changed,
        // propagate impact; else queue entangled subjects for the next pass.
        if (cert.ConvergenceState is ConvergenceState.Contradicted
            or ConvergenceState.RequiresReattestation)
        {
            var impact = await _impact.ResolveAsync(observation.SubjectKoreId,
                $"convergence:{cert.ConvergenceState}", correlationId, ct);
            reevaluate.AddRange(impact.AffectedKoreIds);
            if (impact.RequiringReattestation.Count > 0)
                actions.Add("marked-reattestation");
        }
        else
        {
            var ents = await _entanglements.ForKoreIdAsync(observation.SubjectKoreId, ct);
            reevaluate.AddRange(ents
                .Where(e => e.CurrentState == EntanglementState.Active)
                .SelectMany(e => new[] { e.ParentKoreIdA, e.ParentKoreIdB })
                .Where(id => id != observation.SubjectKoreId).Distinct());
        }

        return new InfinityLoopResult
        {
            KoreId = observation.SubjectKoreId,
            Observation = recorded,
            Genesis = genesis,
            UnifiedState = unified,
            Certificate = cert,
            ReevaluateKoreIds = reevaluate.Distinct().ToArray(),
            AdaptiveActions = actions
        };
    }
}
