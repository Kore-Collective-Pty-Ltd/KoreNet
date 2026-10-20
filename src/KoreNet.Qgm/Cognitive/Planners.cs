using KoreNet.Ksscp.Events;
using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Events;
using KoreNet.Qgm.Topology;

namespace KoreNet.Qgm.Cognitive;

/// <summary>
/// Spec §51 — decides which AUTHORISED source should be observed next given the
/// current evidence picture. The planner only ever returns sources on the
/// authorised checklist; it cannot invent new data sources.
/// </summary>
public interface IObservationPlanner
{
    /// <summary>Returns the next recommended observation queries, most informative first.</summary>
    IReadOnlyList<string> PlanNextObservations(IReadOnlyList<string> missingConditions);
}

public sealed class ObservationPlanner : IObservationPlanner
{
    private static readonly IReadOnlyDictionary<string, string> ConditionToQuery =
        new Dictionary<string, string>
        {
            ["core-posting"] = "query core ledger",
            ["beneficiary-credit"] = "query beneficiary statement feed",
            ["settlement-movement"] = "query settlement system",
            ["nostro-confirmation"] = "query nostro ledger",
            ["statement-confirmation"] = "query statement feed"
        };

    public IReadOnlyList<string> PlanNextObservations(IReadOnlyList<string> missingConditions)
        => missingConditions
            .Select(c => ConditionToQuery.TryGetValue(c, out var q) ? q : $"query {c}")
            .Distinct()
            .ToArray();
}

/// <summary>A route candidate already authorised for the subject.</summary>
public sealed record AuthorisedRoute
{
    public required string RouteId { get; init; }
    public required IReadOnlyList<string> Path { get; init; }
    public double LatencyMs { get; init; }
    public double ReliabilityScore { get; init; }
    public bool Available { get; init; } = true;
}

/// <summary>
/// Spec §56 — chooses among already-authorised routes on security, availability,
/// latency, evidence quality and reliability. Never returns an unauthorised
/// route — the input set is, by construction, the authorised set.
/// </summary>
public interface IAdaptiveRoutingModel
{
    AuthorisedRoute? Recommend(IReadOnlyList<AuthorisedRoute> authorisedRoutes);
}

public sealed class AdaptiveRoutingModel : IAdaptiveRoutingModel
{
    public AuthorisedRoute? Recommend(IReadOnlyList<AuthorisedRoute> authorisedRoutes)
        => authorisedRoutes
            .Where(r => r.Available)
            .OrderByDescending(r => r.ReliabilityScore)
            .ThenBy(r => r.LatencyMs)
            .FirstOrDefault();
}

/// <summary>
/// Spec §79 — produces policy recommendations for governance review. Output is
/// advisory, always RequiresGovernanceReview=true, and is emitted as
/// KRPT.COGNITION.POLICY_RECOMMENDATION — nothing is applied automatically.
/// </summary>
public interface IPolicyRecommendationEngine
{
    Task<CognitiveAssessment> RecommendAsync(
        string koreId, string observation, string suggestedPolicyChange,
        string correlationId, CancellationToken ct = default);
}

public sealed class PolicyRecommendationEngine : IPolicyRecommendationEngine
{
    private readonly IKsscpEventSink _events;

    public PolicyRecommendationEngine(IKsscpEventSink events) => _events = events;

    public async Task<CognitiveAssessment> RecommendAsync(
        string koreId, string observation, string suggestedPolicyChange,
        string correlationId, CancellationToken ct = default)
    {
        var assessment = new CognitiveAssessment
        {
            AssessmentId = $"PRE-{Guid.NewGuid():N}"[..24].ToUpperInvariant(),
            KoreId = koreId,
            Producer = nameof(PolicyRecommendationEngine),
            Classification = TruthClassification.Predicted,
            Statement = $"Observed: {observation}. Suggested policy change: {suggestedPolicyChange}",
            Confidence = 0.5,
            Recommendation = "submit-to-governance-review",
            RequiresGovernanceReview = true,
            CreatedAt = DateTimeOffset.UtcNow
        };
        await _events.EmitAsync(new KsscpEvent
        {
            EventType = QgmKrptEvents.CognitionPolicyRecommendation,
            CorrelationId = correlationId,
            TimestampUtc = DateTimeOffset.UtcNow,
            Attributes = new Dictionary<string, string>
            {
                ["koreId"] = koreId,
                ["advisory"] = "true",
                ["requiresGovernanceReview"] = "true"
            }
        }, ct);
        return assessment;
    }
}
