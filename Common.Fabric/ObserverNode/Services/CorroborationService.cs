// CorroborationService.cs
// Observer Node evidence tier — independence classification over the
// append-only observation store. Read-only: it reports the independence
// picture for a subject; it never promotes truth state, never creates
// evidence, and never executes an operation.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.ObserverNode.Interfaces;
using Common.Fabric.ObserverNode.Models;

namespace Common.Fabric.ObserverNode.Services;

/// <summary>
/// Implements <see cref="ICorroborationService"/> over an
/// <see cref="IObservedEvidenceStore"/>.
/// </summary>
/// <remarks>
/// Verdict rules, evaluated in order:
/// <list type="number">
/// <item><see cref="CorroborationVerdict.Conflicting"/> — any pair of
/// observations on compatible kinds disagrees on a comparable normative fact.
/// Conflict always wins: disagreeing evidence is never averaged away.</item>
/// <item><see cref="CorroborationVerdict.Independent"/> — the corroborating
/// provenance classes include BOTH <see cref="ProvenanceClass.BankOriginated"/>
/// and <see cref="ProvenanceClass.IndependentObserver"/>. This is stricter
/// than counting any two distinct classes on purpose: an internal projection
/// or agent self-report agreeing with a bank record is agreement, not
/// independence — a KoreNet-hosted component reading the same internal record
/// is not a second confirmation.</item>
/// <item><see cref="CorroborationVerdict.InternalOnly"/> — every observation
/// is <see cref="ProvenanceClass.InternalProjection"/> or
/// <see cref="ProvenanceClass.AgentSelfReport"/>.</item>
/// <item><see cref="CorroborationVerdict.SingleSource"/> — everything else:
/// no evidence, a single external origin, or external evidence with no
/// independent corroborating origin.</item>
/// </list>
/// </remarks>
public sealed class CorroborationService : ICorroborationService
{
    /// <summary>Provenance classes that originate outside KoreNet's own stack.</summary>
    private static readonly IReadOnlySet<ProvenanceClass> ExternalClasses =
        new HashSet<ProvenanceClass> { ProvenanceClass.BankOriginated, ProvenanceClass.IndependentObserver };

    /// <summary>Provenance classes that are KoreNet-internal views of reality.</summary>
    private static readonly IReadOnlySet<ProvenanceClass> InternalClasses =
        new HashSet<ProvenanceClass> { ProvenanceClass.InternalProjection, ProvenanceClass.AgentSelfReport };

    private readonly IObservedEvidenceStore _store;
    private readonly Func<ObservedEvidence, IReadOnlyDictionary<string, string>> _comparableFacts;

    /// <summary>
    /// Creates the service.
    /// </summary>
    /// <param name="store">The append-only observation store.</param>
    /// <param name="comparableFacts">
    /// Optional delegate extracting the comparable normative facts from a
    /// record — evidence kinds declare which of their <see cref="ObservedEvidence.Facts"/>
    /// keys are normative (e.g. a status kind may expose only "status" so a
    /// differing "reference" annotation cannot manufacture a conflict).
    /// Defaults to the full <see cref="ObservedEvidence.Facts"/> map.
    /// </param>
    public CorroborationService(
        IObservedEvidenceStore store,
        Func<ObservedEvidence, IReadOnlyDictionary<string, string>>? comparableFacts = null)
    {
        _store = store ?? throw new ArgumentNullException(nameof(store));
        _comparableFacts = comparableFacts ?? DefaultComparableFacts;
    }

    /// <summary>The default extraction: every declared fact is comparable.</summary>
    public static IReadOnlyDictionary<string, string> DefaultComparableFacts(ObservedEvidence evidence)
    {
        ArgumentNullException.ThrowIfNull(evidence);
        return evidence.Facts;
    }

    /// <inheritdoc />
    public async Task<CorroborationReport> FindCorroborationAsync(
        string subjectRef, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(subjectRef))
            throw new ArgumentException("subjectRef is required.", nameof(subjectRef));

        var observations = await _store.QueryAsync(
            new ObservationQuery(SubjectRef: subjectRef), ct).ConfigureAwait(false);

        var conflicts = FindConflicts(observations);
        var corroboratingClasses = CorroboratingClasses(observations);
        var presentClasses = observations
            .Select(o => o.ProvenanceClass)
            .Distinct()
            .OrderBy(c => c)
            .ToList();

        var verdict = Classify(observations, corroboratingClasses, presentClasses, conflicts);

        return new CorroborationReport(
            subjectRef,
            verdict,
            observations,
            presentClasses,
            corroboratingClasses.OrderBy(c => c).ToList(),
            conflicts);
    }

    private CorroborationVerdict Classify(
        IReadOnlyList<ObservedEvidence> observations,
        IReadOnlySet<ProvenanceClass> corroboratingClasses,
        IReadOnlyList<ProvenanceClass> presentClasses,
        IReadOnlyList<CorroborationConflict> conflicts)
    {
        if (conflicts.Count > 0)
            return CorroborationVerdict.Conflicting;

        // Independence requires two distinct EXTERNAL origins agreeing:
        // the bank's own assertion plus an independent observer's record.
        if (corroboratingClasses.Contains(ProvenanceClass.BankOriginated)
            && corroboratingClasses.Contains(ProvenanceClass.IndependentObserver))
        {
            return CorroborationVerdict.Independent;
        }

        if (observations.Count > 0 && presentClasses.All(c => InternalClasses.Contains(c)))
            return CorroborationVerdict.InternalOnly;

        return CorroborationVerdict.SingleSource;
    }

    /// <summary>
    /// Distinct provenance classes participating in at least one corroborating
    /// pair (same subject — given by the query — compatible kinds, different
    /// provenance class and different observer).
    /// </summary>
    private static HashSet<ProvenanceClass> CorroboratingClasses(
        IReadOnlyList<ObservedEvidence> observations)
    {
        var classes = new HashSet<ProvenanceClass>();
        for (var i = 0; i < observations.Count; i++)
        {
            for (var j = i + 1; j < observations.Count; j++)
            {
                if (observations[i].Corroborates(observations[j]))
                {
                    classes.Add(observations[i].ProvenanceClass);
                    classes.Add(observations[j].ProvenanceClass);
                }
            }
        }
        return classes;
    }

    /// <summary>
    /// Detects normative-fact disagreements between pairs of observations on
    /// compatible kinds. Unlike corroboration, conflict detection ignores
    /// provenance — two records from the same origin that disagree are still
    /// a conflict worth surfacing.
    /// </summary>
    private List<CorroborationConflict> FindConflicts(
        IReadOnlyList<ObservedEvidence> observations)
    {
        var conflicts = new List<CorroborationConflict>();
        for (var i = 0; i < observations.Count; i++)
        {
            for (var j = i + 1; j < observations.Count; j++)
            {
                var first = observations[i];
                var second = observations[j];
                if (!ObservedEvidence.AreKindsCompatible(first.Kind, second.Kind))
                    continue;

                var firstFacts = _comparableFacts(first);
                var secondFacts = _comparableFacts(second);
                foreach (var key in firstFacts.Keys)
                {
                    if (secondFacts.TryGetValue(key, out var secondValue)
                        && !string.Equals(firstFacts[key], secondValue, StringComparison.Ordinal))
                    {
                        conflicts.Add(new CorroborationConflict(
                            key, first, second, firstFacts[key], secondValue));
                    }
                }
            }
        }
        return conflicts;
    }
}
