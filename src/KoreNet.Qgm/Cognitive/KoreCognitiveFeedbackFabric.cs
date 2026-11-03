using System.Collections.Concurrent;
using KoreNet.Qgm.Domain;

namespace KoreNet.Qgm.Cognitive;

/// <summary>
/// Spec §46–§50 — the cognitive feedback plane above the Truth Plane. Learns
/// patterns, flags anomalies, predicts gaps and recommends actions — it NEVER
/// manufactures authoritative truth. All output flows through
/// <see cref="CognitiveInferenceClassifier"/>; the two planes stay separate.
/// </summary>
public interface IKoreCognitiveFeedbackFabric
{
    IEvidenceGapDetector EvidenceGaps { get; }
    IEntanglementAnomalyDetector EntanglementAnomalies { get; }
    ITopologyAnomalyDetector TopologyAnomalies { get; }
    IConvergencePredictor ConvergencePredictions { get; }
    ITrustRiskModel TrustRisk { get; }
    IObservationPlanner ObservationPlanner { get; }
    IAdaptiveRoutingModel AdaptiveRouting { get; }
    IPolicyRecommendationEngine PolicyRecommendations { get; }
    IModelGovernanceRegistry Models { get; }
    IModelDriftMonitor Drift { get; }
    /// <summary>Store an assessment after sanitising its classification (§47).</summary>
    CognitiveAssessment Record(CognitiveAssessment assessment);
    IReadOnlyList<CognitiveAssessment> AssessmentsFor(string koreId);
}

public sealed class KoreCognitiveFeedbackFabric : IKoreCognitiveFeedbackFabric
{
    private readonly ConcurrentDictionary<string, ConcurrentBag<CognitiveAssessment>> _assessments = new();

    public KoreCognitiveFeedbackFabric(
        IEvidenceGapDetector evidenceGaps,
        IEntanglementAnomalyDetector entanglementAnomalies,
        ITopologyAnomalyDetector topologyAnomalies,
        IConvergencePredictor convergencePredictions,
        ITrustRiskModel trustRisk,
        IObservationPlanner observationPlanner,
        IAdaptiveRoutingModel adaptiveRouting,
        IPolicyRecommendationEngine policyRecommendations,
        IModelGovernanceRegistry models,
        IModelDriftMonitor drift)
    {
        EvidenceGaps = evidenceGaps;
        EntanglementAnomalies = entanglementAnomalies;
        TopologyAnomalies = topologyAnomalies;
        ConvergencePredictions = convergencePredictions;
        TrustRisk = trustRisk;
        ObservationPlanner = observationPlanner;
        AdaptiveRouting = adaptiveRouting;
        PolicyRecommendations = policyRecommendations;
        Models = models;
        Drift = drift;
    }

    public IEvidenceGapDetector EvidenceGaps { get; }
    public IEntanglementAnomalyDetector EntanglementAnomalies { get; }
    public ITopologyAnomalyDetector TopologyAnomalies { get; }
    public IConvergencePredictor ConvergencePredictions { get; }
    public ITrustRiskModel TrustRisk { get; }
    public IObservationPlanner ObservationPlanner { get; }
    public IAdaptiveRoutingModel AdaptiveRouting { get; }
    public IPolicyRecommendationEngine PolicyRecommendations { get; }
    public IModelGovernanceRegistry Models { get; }
    public IModelDriftMonitor Drift { get; }

    public CognitiveAssessment Record(CognitiveAssessment assessment)
    {
        var safe = CognitiveInferenceClassifier.Sanitise(assessment);
        _assessments.GetOrAdd(safe.KoreId, _ => new ConcurrentBag<CognitiveAssessment>()).Add(safe);
        return safe;
    }

    public IReadOnlyList<CognitiveAssessment> AssessmentsFor(string koreId)
        => _assessments.TryGetValue(koreId, out var bag) ? bag.ToArray() : Array.Empty<CognitiveAssessment>();
}
