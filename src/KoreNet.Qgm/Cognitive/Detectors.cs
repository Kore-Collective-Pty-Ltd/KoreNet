using System.Collections.Concurrent;
using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Events;
using KoreNet.Qgm.Topology;
using KoreNet.Qgm.Truth;

namespace KoreNet.Qgm.Cognitive;

/// <summary>
/// Spec §55 — detects which evidence legs of a payment/settlement are missing and
/// recommends the next authorised query. Output is PREDICTED, never observed fact.
/// </summary>
public interface IEvidenceGapDetector
{
    Task<CognitiveAssessment?> DetectAsync(string koreId, string correlationId, CancellationToken ct = default);
}

public sealed class EvidenceGapDetector : IEvidenceGapDetector
{
    private readonly IBankTruthRoot _truth;
    private readonly IKsscpEventSink _events;

    /// <summary>The canonical evidence checklist for settlement truth (§26 legs).</summary>
    private static readonly (BankTruthView View, string State, string Query)[] Checklist =
    {
        (BankTruthView.PaymentLifecycle, "SOURCE_DEBITED", "query payment hub"),
        (BankTruthView.CoreLedger, "POSTED", "query core ledger"),
        (BankTruthView.CustomerAccount, "CREDITED", "query beneficiary statement"),
        (BankTruthView.Settlement, "SETTLED", "query settlement system"),
        (BankTruthView.Nostro, "MATCHED", "query nostro ledger"),
        (BankTruthView.Statement, "CONFIRMED", "query statement feed"),
        (BankTruthView.Suspense, "CLEAR", "query suspense ledger")
    };

    public EvidenceGapDetector(IBankTruthRoot truth, IKsscpEventSink events)
    {
        _truth = truth;
        _events = events;
    }

    public async Task<CognitiveAssessment?> DetectAsync(string koreId, string correlationId, CancellationToken ct = default)
    {
        var assertions = await _truth.AssertionsForAsync(koreId, ct);
        var gaps = Checklist
            .Where(c => !assertions.Any(a => a.View == c.View
                && a.State.Equals(c.State, StringComparison.OrdinalIgnoreCase)))
            .ToArray();
        if (gaps.Length == 0)
            return null;

        var assessment = new CognitiveAssessment
        {
            AssessmentId = $"GAP-{Guid.NewGuid():N}"[..24].ToUpperInvariant(),
            KoreId = koreId,
            Producer = nameof(EvidenceGapDetector),
            Classification = TruthClassification.Predicted,
            Statement = $"Missing evidence legs: {string.Join(", ", gaps.Select(g => $"{g.View}:{g.State}"))}",
            Confidence = Math.Min(0.99, 0.5 + 0.07 * gaps.Length),
            SupportingRefs = assertions.Select(a => a.AssertionId).ToArray(),
            Recommendation = string.Join("; ", gaps.Select(g => g.Query).Distinct())
        };
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = QgmKrptEvents.CognitionEvidenceGapDetected,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["koreId"] = koreId, ["gaps"] = gaps.Length.ToString(),
                ["classification"] = "PREDICTED"
            }
        }, ct);
        return assessment;
    }
}

/// <summary>
/// Spec §52 — learns the normal relationship pattern for a KoreID (node, tenant,
/// route, settlement path) and flags departures as ENTANGLEMENT_ANOMALY. Anomaly
/// ≠ fraud: it raises the verification bar, it does not accuse.
/// </summary>
public interface IEntanglementAnomalyDetector
{
    Task<CognitiveAssessment?> EvaluateAsync(EntanglementRecord candidate, string correlationId, CancellationToken ct = default);
}

public sealed class EntanglementAnomalyDetector : IEntanglementAnomalyDetector
{
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IKsscpEventSink _events;

    public EntanglementAnomalyDetector(IKoreEntanglementFabric entanglements, IKsscpEventSink events)
    {
        _entanglements = entanglements;
        _events = events;
    }

    public async Task<CognitiveAssessment?> EvaluateAsync(
        EntanglementRecord candidate, string correlationId, CancellationToken ct = default)
    {
        var history = await _entanglements.ForKoreIdAsync(candidate.ParentKoreIdA, ct);
        var prior = history.Where(e => e.EntanglementKoreId != candidate.EntanglementKoreId).ToArray();
        if (prior.Length == 0)
            return null; // no baseline — nothing learned yet, no suspicion either

        var anomalies = new List<string>();
        var knownPaths = prior.SelectMany(e => e.LogicalPath).ToHashSet();
        var knownMonetary = prior.SelectMany(e => e.MonetaryPath).ToHashSet();
        var knownJurisdictions = prior.Select(e => e.Jurisdiction).Where(j => j is not null).ToHashSet();

        if (candidate.LogicalPath.Any(p => !knownPaths.Contains(p)) && knownPaths.Count > 0)
            anomalies.Add("new-logical-path");
        if (candidate.MonetaryPath.Any(p => !knownMonetary.Contains(p)) && knownMonetary.Count > 0)
            anomalies.Add("new-monetary-path");
        if (candidate.Jurisdiction is not null && knownJurisdictions.Count > 0
            && !knownJurisdictions.Contains(candidate.Jurisdiction))
            anomalies.Add("new-jurisdiction");

        if (anomalies.Count == 0)
            return null;

        await _events.EmitAsync(new KsscpEvent
        {
            EventType = QgmKrptEvents.EntanglementAnomaly,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["entanglementKoreId"] = candidate.EntanglementKoreId,
                ["anomalies"] = string.Join(",", anomalies)
            }
        }, ct);

        return new CognitiveAssessment
        {
            AssessmentId = $"EAN-{Guid.NewGuid():N}"[..24].ToUpperInvariant(),
            KoreId = candidate.ParentKoreIdA,
            Producer = nameof(EntanglementAnomalyDetector),
            Classification = TruthClassification.Predicted,
            Statement = $"Relationship departs learned baseline: {string.Join(", ", anomalies)}",
            Confidence = 0.6,
            Recommendation = "require-stronger-verification",
            RequiresGovernanceReview = false
        };
    }
}

/// <summary>Spec §39/§48 — detects observed paths that deviate from intended topology.</summary>
public interface ITopologyAnomalyDetector
{
    CognitiveAssessment? Evaluate(string koreId, TopologyPlane plane,
        IReadOnlyList<string> intended, IReadOnlyList<string> observed);
}

public sealed class TopologyAnomalyDetector : ITopologyAnomalyDetector
{
    private readonly IQgmEntanglementMap _map;

    public TopologyAnomalyDetector(IQgmEntanglementMap map) => _map = map;

    public CognitiveAssessment? Evaluate(string koreId, TopologyPlane plane,
        IReadOnlyList<string> intended, IReadOnlyList<string> observed)
    {
        if (_map.PathMatches(plane, intended, observed))
            return null;
        return new CognitiveAssessment
        {
            AssessmentId = $"TAN-{Guid.NewGuid():N}"[..24].ToUpperInvariant(),
            KoreId = koreId,
            Producer = nameof(TopologyAnomalyDetector),
            Classification = TruthClassification.Predicted,
            Statement = $"Observed {plane} path diverges from intended: {string.Join("→", observed)}",
            Confidence = 0.7,
            Recommendation = "raise-anomaly;verify-endpoint-identity"
        };
    }
}
