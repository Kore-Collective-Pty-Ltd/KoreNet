using KoreNet.Qgm.Domain;
using KoreNet.Qgm.Entanglement;
using KoreNet.Qgm.Truth;

namespace KoreNet.Qgm.Cognitive;

/// <summary>
/// Spec §54 — predicts the likely next state, missing evidence and contradiction
/// source for a KoreID. Every prediction is labelled PREDICTED — never OBSERVED.
/// </summary>
public interface IConvergencePredictor
{
    Task<CognitiveAssessment> PredictAsync(string koreId, CancellationToken ct = default);
}

public sealed class ConvergencePredictor : IConvergencePredictor
{
    private readonly IBankTruthRoot _truth;
    private readonly IKoreEntanglementFabric _entanglements;

    public ConvergencePredictor(IBankTruthRoot truth, IKoreEntanglementFabric entanglements)
    {
        _truth = truth;
        _entanglements = entanglements;
    }

    public async Task<CognitiveAssessment> PredictAsync(string koreId, CancellationToken ct = default)
    {
        var assertions = await _truth.AssertionsForAsync(koreId, ct);
        var candidate = await _truth.EvaluateTruthCandidateAsync(koreId, ct);

        var predictedNext = candidate.IsCandidate ? "CONVERGED"
            : candidate.Contradictions.Count > 0 ? "CONTRADICTED"
            : assertions.Count == 0 ? "REQUIRES_REOBSERVATION" : "PARTIALLY_CONVERGED";

        return new CognitiveAssessment
        {
            AssessmentId = $"CPR-{Guid.NewGuid():N}"[..24].ToUpperInvariant(),
            KoreId = koreId,
            Producer = nameof(ConvergencePredictor),
            Classification = TruthClassification.Predicted,
            Statement = $"Likely next convergence state: {predictedNext}; "
                + (candidate.MissingConditions.Count > 0
                    ? $"likely missing evidence: {string.Join(",", candidate.MissingConditions)}"
                    : "no evident gaps"),
            Confidence = candidate.IsCandidate ? 0.9 : 0.55 + 0.05 * assertions.Count,
            SupportingRefs = assertions.Select(a => a.AssertionId).ToArray()
        };
    }
}

/// <summary>
/// Spec §53 — a non-authoritative trust-risk signal derived from certificate
/// anomalies, new relationships, topology deviations, failed handshakes and
/// contradictory evidence. Influences verification requirements; never overrides
/// explicit sovereign/institutional rules.
/// </summary>
public interface ITrustRiskModel
{
    /// <summary>Score 0.0 (clean) → 1.0 (maximum suspicion). Advisory only.</summary>
    Task<double> ScoreAsync(string koreId, CancellationToken ct = default);
}

public sealed class TrustRiskModel : ITrustRiskModel
{
    private readonly IKoreEntanglementFabric _entanglements;
    private readonly IBankTruthRoot _truth;

    public TrustRiskModel(IKoreEntanglementFabric entanglements, IBankTruthRoot truth)
    {
        _entanglements = entanglements;
        _truth = truth;
    }

    public async Task<double> ScoreAsync(string koreId, CancellationToken ct = default)
    {
        var entanglements = await _entanglements.ForKoreIdAsync(koreId, ct);
        var assertions = await _truth.AssertionsForAsync(koreId, ct);
        var score = 0.0;

        score += 0.3 * entanglements.Count(e => e.CurrentState == EntanglementState.RequiresReattestation);
        score += 0.25 * entanglements.Count(e => e.CurrentState == EntanglementState.Revoked);
        score += 0.4 * (assertions.Any(a => a.State.Equals("REVERSED", StringComparison.OrdinalIgnoreCase)) ? 1 : 0);
        score += 0.3 * (assertions.Any(a => a.State.Equals("NOT_POSTED", StringComparison.OrdinalIgnoreCase)) ? 1 : 0);
        return Math.Min(1.0, score);
    }
}
