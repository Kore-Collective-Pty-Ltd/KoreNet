using KoreNet.Ksscp.Events;
using KoreNet.Ksscp.Registry;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;
using KoreNet.Qgm.Genesis;
using KoreNet.Qgm.Identity;
using KoreNet.Qgm.Presence;
using KoreNet.Qgm.Topology;
using KoreNet.Qgm.Truth;

namespace KoreNet.Qgm.Convergence;

/// <summary>
/// Spec §33–§41 — the convergence engine. Determines whether the independent
/// states around a KoreID agree. Convergence is agreement, NOT finality (§85):
/// finality remains the FinalityConsensusEngine's verdict over evidence classes.
/// </summary>
public interface IKoreConvergenceEngine
{
    Task<KoreConvergenceCertificate> EvaluateAsync(string koreId, string correlationId, CancellationToken ct = default);
}

public sealed class KoreConvergenceEngine : IKoreConvergenceEngine
{
    private readonly KsscpRegistries _registries;
    private readonly IKoreIdFacetRegistry _facets;
    private readonly IKoreInformationGenesisFabric _genesis;
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKorePresenceFabric _presence;
    private readonly IQgmEntanglementMap _map;
    private readonly IBankTruthRoot _bankTruth;
    private readonly IKsscpEventSink _events;

    public KoreConvergenceEngine(
        KsscpRegistries registries,
        IKoreIdFacetRegistry facets,
        IKoreInformationGenesisFabric genesis,
        IKoreEntanglementFabric entanglements,
        IKorePresenceFabric presence,
        IQgmEntanglementMap map,
        IBankTruthRoot bankTruth,
        IKsscpEventSink events)
    {
        _registries = registries;
        _facets = facets;
        _genesis = genesis;
        _entanglements = entanglements;
        _presence = presence;
        _map = map;
        _bankTruth = bankTruth;
        _events = events;
    }

    public async Task<KoreConvergenceCertificate> EvaluateAsync(
        string koreId, string correlationId, CancellationToken ct = default)
    {
        var now = DateTimeOffset.UtcNow;
        var facets = await _facets.FacetsForAsync(koreId, ct);
        var genesis = await _genesis.ForKoreIdAsync(koreId, ct);
        var entanglements = await _entanglements.ForKoreIdAsync(koreId, ct);
        var observations = await _entanglements.ObservationsForAsync(koreId, ct);
        var presence = await _presence.PresenceForAsync(koreId, ct);
        var assertions = await _bankTruth.AssertionsForAsync(koreId, ct);

        var verdicts = new Dictionary<ConvergenceDomain, DomainConvergenceVerdict>();

        // §34 Identity — facets resolve consistently to this KoreID.
        var revoked = facets.Where(f => !f.IsEffective(now)).ToArray();
        verdicts[ConvergenceDomain.Identity] = facets.Count == 0
            ? Verdict(ConvergenceDomain.Identity, ConvergenceState.RequiresReobservation, "no-facets")
            : revoked.Length == 0
                ? Verdict(ConvergenceDomain.Identity, ConvergenceState.Converged, null)
                : Verdict(ConvergenceDomain.Identity, ConvergenceState.PartiallyConverged,
                    $"revoked-facets:{revoked.Length}");

        // §35 Trust — mandates/delegations on trust paths are effective; no
        // entanglement is stuck requiring re-attestation.
        var reattest = entanglements.Where(e => e.CurrentState == EntanglementState.RequiresReattestation).ToArray();
        var mandateIds = entanglements.Select(e => e.MandateId).Where(m => m is not null).Distinct().ToArray();
        var mandatesOk = true;
        foreach (var mid in mandateIds)
        {
            var m = await _registries.Mandate.GetAsync(mid!, ct);
            if (m is null || !m.IsEffective(now)) { mandatesOk = false; break; }
        }
        verdicts[ConvergenceDomain.Trust] =
            reattest.Length > 0 ? Verdict(ConvergenceDomain.Trust, ConvergenceState.RequiresReattestation,
                    $"entanglements:{reattest.Length}")
                : !mandatesOk ? Verdict(ConvergenceDomain.Trust, ConvergenceState.Divergent, "mandate-ineffective")
                : Verdict(ConvergenceDomain.Trust, ConvergenceState.Converged, null);

        // §36 Presence — contradictory presence claims (same kind ACTIVE at two
        // nodes simultaneously) are impossible and flagged.
        var presenceGroups = presence
            .Where(p => p.State == PresenceState.Active)
            .GroupBy(p => p.Kind)
            .Where(g => g.Select(p => p.NodeId).Distinct().Count() > 1)
            .ToArray();
        verdicts[ConvergenceDomain.Presence] =
            presence.Count == 0 ? Verdict(ConvergenceDomain.Presence, ConvergenceState.RequiresReobservation, "no-presence")
            : presenceGroups.Length > 0 ? Verdict(ConvergenceDomain.Presence, ConvergenceState.Contradicted,
                    $"conflicting-active:{string.Join(",", presenceGroups.Select(g => g.Key))}")
            : Verdict(ConvergenceDomain.Presence, ConvergenceState.Converged, null);

        // §37 Observation — independent observers' outcomes on the same aspect
        // must not disagree.
        var contradictions = new List<string>();
        foreach (var grp in observations.Where(o => o.ObservationType is not null)
                     .GroupBy(o => o.ObservationType))
        {
            var outcomes = grp.Select(o => o.Outcome).Where(o => o is not null).Distinct().ToArray();
            var conflicts = outcomes.Where(a =>
                outcomes.Any(b => IsContradicting(a!, b!))).ToArray();
            if (conflicts.Length > 0)
                contradictions.Add($"{grp.Key}:{string.Join("vs", conflicts)}");
        }
        verdicts[ConvergenceDomain.Observation] =
            contradictions.Count > 0 ? Verdict(ConvergenceDomain.Observation, ConvergenceState.Contradicted,
                    string.Join(";", contradictions))
            : observations.Select(o => o.ObserverKoreId).Distinct().Count() > 1
                ? Verdict(ConvergenceDomain.Observation, ConvergenceState.Converged, null)
            : observations.Count == 1
                ? Verdict(ConvergenceDomain.Observation, ConvergenceState.PartiallyConverged, "single-observer")
            : Verdict(ConvergenceDomain.Observation, ConvergenceState.RequiresReobservation, "no-observations");

        // Authority — every active entanglement carries an authority chain.
        var unmandated = entanglements
            .Where(e => e.CurrentState == EntanglementState.Active && e.MandateId is null)
            .ToArray();
        verdicts[ConvergenceDomain.Authority] =
            unmandated.Length > 0 ? Verdict(ConvergenceDomain.Authority, ConvergenceState.Divergent,
                    $"unmandated:{unmandated.Length}")
            : Verdict(ConvergenceDomain.Authority, ConvergenceState.Converged, null);

        // §38 Monetary — instruction → debit → rail → receipt → posting → credit →
        // settlement → nostro → statement. Missing legs are partial; explicit
        // disagreement is contradiction.
        var candidate = await _bankTruth.EvaluateTruthCandidateAsync(koreId, ct);
        if (candidate.Contradictions.Count > 0)
            contradictions.AddRange(candidate.Contradictions.Select(c => $"monetary:{c}"));
        verdicts[ConvergenceDomain.Monetary] =
            candidate.Contradictions.Count > 0 ? Verdict(ConvergenceDomain.Monetary, ConvergenceState.Contradicted,
                    string.Join(";", candidate.Contradictions))
            : candidate.IsCandidate ? Verdict(ConvergenceDomain.Monetary, ConvergenceState.Converged, null)
            : assertions.Count == 0
                ? Verdict(ConvergenceDomain.Monetary, ConvergenceState.RequiresReobservation, "no-monetary-assertions")
            : Verdict(ConvergenceDomain.Monetary, ConvergenceState.PartiallyConverged,
                    $"missing:{string.Join(",", candidate.MissingConditions)}");

        // Ledger — core posting assertion present and not contradicted.
        var ledgerPosted = assertions.Any(a =>
            a.View is BankTruthView.CoreLedger or BankTruthView.Common
            && a.State.Equals("POSTED", StringComparison.OrdinalIgnoreCase));
        var ledgerNotPosted = assertions.Any(a =>
            a.View is BankTruthView.CoreLedger or BankTruthView.Common
            && a.State.Equals("NOT_POSTED", StringComparison.OrdinalIgnoreCase));
        verdicts[ConvergenceDomain.Ledger] =
            ledgerPosted && ledgerNotPosted ? Verdict(ConvergenceDomain.Ledger, ConvergenceState.Contradicted, "posted-vs-not-posted")
            : ledgerPosted ? Verdict(ConvergenceDomain.Ledger, ConvergenceState.Converged, null)
            : ledgerNotPosted ? Verdict(ConvergenceDomain.Ledger, ConvergenceState.Divergent, "not-posted")
            : Verdict(ConvergenceDomain.Ledger, ConvergenceState.RequiresReobservation, "no-ledger-assertion");

        // Settlement — settlement movement corroborated by settlement OR external rail view.
        var settled = assertions.Any(a => a.View is BankTruthView.Settlement
            && a.State.Equals("SETTLED", StringComparison.OrdinalIgnoreCase));
        var railSettled = assertions.Any(a => a.View is BankTruthView.ExternalRailEvidence
            && a.State.Equals("SETTLED", StringComparison.OrdinalIgnoreCase));
        var settleFailed = assertions.Any(a => a.View is BankTruthView.Settlement
            && a.State.Equals("FAILED", StringComparison.OrdinalIgnoreCase));
        verdicts[ConvergenceDomain.Settlement] =
            settled && railSettled ? Verdict(ConvergenceDomain.Settlement, ConvergenceState.Converged, null)
            : settleFailed ? Verdict(ConvergenceDomain.Settlement, ConvergenceState.Contradicted, "settlement-failed")
            : settled || railSettled ? Verdict(ConvergenceDomain.Settlement, ConvergenceState.PartiallyConverged, "single-source")
            : Verdict(ConvergenceDomain.Settlement, ConvergenceState.RequiresReobservation, "no-settlement-assertion");

        // §39 Topology — every hop in every entanglement path must exist on the
        // corresponding plane.
        var topoMissing = new List<string>();
        foreach (var e in entanglements.Where(e => e.CurrentState == EntanglementState.Active))
        {
            CheckPath(_map.Physical, e.PhysicalPath, topoMissing);
            CheckPath(_map.Logical, e.LogicalPath, topoMissing);
            CheckPath(_map.Trust, e.TrustPath, topoMissing);
            CheckPath(_map.Monetary, e.MonetaryPath, topoMissing);
        }
        verdicts[ConvergenceDomain.Topology] =
            topoMissing.Count > 0 ? Verdict(ConvergenceDomain.Topology, ConvergenceState.Divergent,
                    string.Join(";", topoMissing.Take(5)))
            : Verdict(ConvergenceDomain.Topology, ConvergenceState.Converged, null);

        // §40 Temporal — outcomes claiming completion before the KoreID's genesis
        // record exists are impossible.
        var createdAt = genesis.OrderBy(g => g.CreatedAt).FirstOrDefault()?.CreatedAt;
        var impossible = createdAt is null ? Array.Empty<ObservationRecord>()
            : observations.Where(o => o.ObservedAt < createdAt
                && o.Outcome is "SETTLED" or "POSTED" or "CREDITED").ToArray();
        verdicts[ConvergenceDomain.Temporal] =
            impossible.Length > 0 ? Verdict(ConvergenceDomain.Temporal, ConvergenceState.Contradicted,
                    $"pre-genesis-outcomes:{impossible.Length}")
            : Verdict(ConvergenceDomain.Temporal, ConvergenceState.Converged, null);

        // Evidence — assertions carry hashes and genesis exists.
        var unevidenced = assertions.Count(a => a.EvidenceHash is null);
        verdicts[ConvergenceDomain.Evidence] =
            genesis.Count == 0 && assertions.Count == 0
                ? Verdict(ConvergenceDomain.Evidence, ConvergenceState.RequiresReobservation, "no-evidence")
            : unevidenced > 0
                ? Verdict(ConvergenceDomain.Evidence, ConvergenceState.PartiallyConverged,
                    $"unevidenced-assertions:{unevidenced}")
            : Verdict(ConvergenceDomain.Evidence, ConvergenceState.Converged, null);

        var overall = Aggregate(verdicts.Values.Select(v => v.State).ToArray());
        var certificate = new KoreConvergenceCertificate
        {
            KoreId = koreId,
            ConvergenceState = overall,
            Verdicts = verdicts,
            EvidenceRefs = genesis.Select(g => g.GenesisId)
                .Concat(assertions.Select(a => a.AssertionId)).ToArray(),
            Contradictions = contradictions,
            PolicyVersion = Unification.KoreUnificationFabric.PolicyVersion,
            Timestamp = now,
            Signatures = new[] { $"qgm-engine|{koreId}|{now:O}" }
        };

        var evt = overall switch
        {
            ConvergenceState.Converged => QgmKrptEvents.ConvergenceConverged,
            ConvergenceState.PartiallyConverged => QgmKrptEvents.ConvergencePartial,
            ConvergenceState.Divergent => QgmKrptEvents.ConvergenceDivergent,
            ConvergenceState.Contradicted => QgmKrptEvents.ConvergenceContradicted,
            ConvergenceState.Stale => QgmKrptEvents.ConvergenceStale,
            ConvergenceState.RequiresReobservation => QgmKrptEvents.ConvergenceReobserve,
            _ => QgmKrptEvents.ConvergenceReattest
        };
        await Emit(evt, correlationId,
            ("koreId", koreId), ("state", overall.ToString()),
            ("contradictions", certificate.Contradictions.Count.ToString()));
        return certificate;
    }

    private static void CheckPath(TopologyGraph graph, IReadOnlyList<string> path, List<string> missing)
    {
        for (var i = 0; i + 1 < path.Count; i++)
            if (graph.Path(path[i], path[i + 1]).Count == 0)
                missing.Add($"{graph.Plane}:{path[i]}->{path[i + 1]}");
    }

    private static bool IsContradicting(string a, string b)
        => (a.Equals("POSTED", StringComparison.OrdinalIgnoreCase) && b.Equals("NOT_POSTED", StringComparison.OrdinalIgnoreCase))
           || (a.Equals("NOT_POSTED", StringComparison.OrdinalIgnoreCase) && b.Equals("POSTED", StringComparison.OrdinalIgnoreCase))
           || (a.Equals("SETTLED", StringComparison.OrdinalIgnoreCase) && b.Equals("FAILED", StringComparison.OrdinalIgnoreCase))
           || (a.Equals("FAILED", StringComparison.OrdinalIgnoreCase) && b.Equals("SETTLED", StringComparison.OrdinalIgnoreCase));

    private static ConvergenceState Aggregate(IReadOnlyList<ConvergenceState> states)
    {
        if (states.Contains(ConvergenceState.Contradicted)) return ConvergenceState.Contradicted;
        if (states.Contains(ConvergenceState.RequiresReattestation)) return ConvergenceState.RequiresReattestation;
        if (states.Contains(ConvergenceState.Divergent)) return ConvergenceState.Divergent;
        if (states.Contains(ConvergenceState.Stale)) return ConvergenceState.Stale;
        if (states.Contains(ConvergenceState.RequiresReobservation)) return ConvergenceState.RequiresReobservation;
        if (states.Contains(ConvergenceState.PartiallyConverged)) return ConvergenceState.PartiallyConverged;
        return ConvergenceState.Converged;
    }

    private static DomainConvergenceVerdict Verdict(ConvergenceDomain d, ConvergenceState s, string? reason)
        => new() { Domain = d, State = s, Reason = reason };

    private ValueTask Emit(string type, string correlationId, params (string Key, string Value)[] attrs)
        => _events.EmitAsync(new KsscpEvent
        {
            EventType = type,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = attrs.ToDictionary(a => a.Key, a => a.Value)
        });
}
