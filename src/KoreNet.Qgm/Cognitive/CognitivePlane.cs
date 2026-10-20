using System.Collections.Concurrent;
using KoreNet.Qgm.Domain;

namespace KoreNet.Qgm.Cognitive;

/// <summary>
/// Spec §47 — the boundary between the TRUTH PLANE and the COGNITIVE PLANE.
/// AI/ML output is classified separately from evidence; an inference can never
/// automatically become authoritative truth.
/// </summary>
public static class CognitiveInferenceClassifier
{
    private static readonly TruthClassification[] CognitiveOnly =
        { TruthClassification.Predicted, TruthClassification.Inferred };

    /// <summary>True iff the classification is permitted on the cognitive plane.</summary>
    public static bool IsCognitiveClassification(TruthClassification c)
        => CognitiveOnly.Contains(c);

    /// <summary>Clamp any assessment to a cognitive-plane classification.</summary>
    public static CognitiveAssessment Sanitise(CognitiveAssessment a)
        => IsCognitiveClassification(a.Classification)
            ? a
            : a with { Classification = TruthClassification.Predicted };

    /// <summary>
    /// Promotion gate: cognitive output may only reach AUTHORITATIVE through a
    /// real evidence record — never by reclassification.
    /// </summary>
    public static bool MayPromoteToAuthoritative(TruthClassification proposed, bool hasIndependentEvidence)
        => proposed == TruthClassification.Authoritative && hasIndependentEvidence;
}

/// <summary>Spec §77 — registry of model governance records for cognitive components.</summary>
public interface IModelGovernanceRegistry
{
    void Register(ModelGovernanceRecord model);
    ModelGovernanceRecord? Get(string modelId);
    IReadOnlyList<ModelGovernanceRecord> All { get; }
    bool ApproveForDeployment(string modelId);
}

public sealed class ModelGovernanceRegistry : IModelGovernanceRegistry
{
    private readonly ConcurrentDictionary<string, ModelGovernanceRecord> _models = new();

    public void Register(ModelGovernanceRecord model) => _models[model.ModelId] = model;
    public ModelGovernanceRecord? Get(string modelId) => _models.TryGetValue(modelId, out var m) ? m : null;
    public IReadOnlyList<ModelGovernanceRecord> All => _models.Values.ToArray();

    /// <summary>Only a PROPOSED model may be approved; approval records the deploy stamp.
    /// Retraining/redeploying a high-impact model without a fresh approval is not
    /// expressible through this API (§78–§79).</summary>
    public bool ApproveForDeployment(string modelId)
    {
        if (!_models.TryGetValue(modelId, out var m) || m.ApprovalState != "PROPOSED")
            return false;
        _models[modelId] = m with { ApprovalState = "APPROVED" };
        return true;
    }
}

/// <summary>
/// Spec §78 — drift monitor. Tracks rolling feature distributions per model and
/// flags drift when observed behaviour departs from the trained baseline. Drift is
/// a signal for governance review — never a trigger to silently retrain.
/// </summary>
public interface IModelDriftMonitor
{
    void Observe(string modelId, string feature, double value);
    /// <summary>Returns true when the feature's recent mean departs baseline by more
    /// than <paramref name="thresholdFactor"/>×.</summary>
    bool IsDrifting(string modelId, string feature, double thresholdFactor = 2.0);
}

public sealed class ModelDriftMonitor : IModelDriftMonitor
{
    private readonly ConcurrentDictionary<(string Model, string Feature), List<double>> _series = new();
    private const int Window = 200;

    public void Observe(string modelId, string feature, double value)
    {
        var l = _series.GetOrAdd((modelId, feature), _ => new List<double>());
        lock (l)
        {
            l.Add(value);
            if (l.Count > Window) l.RemoveAt(0);
        }
    }

    public bool IsDrifting(string modelId, string feature, double thresholdFactor = 2.0)
    {
        if (!_series.TryGetValue((modelId, feature), out var l))
            return false;
        lock (l)
        {
            if (l.Count < 20) return false;
            var half = l.Count / 2;
            var baseline = l.Take(half).Average();
            var recent = l.Skip(half).Average();
            if (baseline == 0) return Math.Abs(recent) > 0.5;
            return Math.Abs(recent - baseline) / Math.Abs(baseline) > thresholdFactor;
        }
    }
}
