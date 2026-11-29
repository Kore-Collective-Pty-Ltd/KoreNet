namespace KoreNet.Qgm.Domain;

/// <summary>
/// Spec §46–§54 — a cognitive-plane output: what AI/ML predicts, infers, suspects
/// or recommends. Always carries <see cref="TruthClassification.Predicted"/> or
/// <see cref="TruthClassification.Inferred"/> — never Authoritative.
/// </summary>
public sealed record CognitiveAssessment
{
    public required string AssessmentId { get; init; }
    public required string KoreId { get; init; }
    /// <summary>Producing component, e.g. ConvergencePredictor, EvidenceGapDetector.</summary>
    public required string Producer { get; init; }
    /// <summary>TruthClassification.Predicted or .Inferred — enforced by the classifier.</summary>
    public required TruthClassification Classification { get; init; }
    public required string Statement { get; init; }
    public double Confidence { get; init; }
    public IReadOnlyList<string> SupportingRefs { get; init; } = Array.Empty<string>();
    /// <summary>Recommended next authorised action (e.g. query statement feed).</summary>
    public string? Recommendation { get; init; }
    /// <summary>Whether a human/governance decision is required before acting (§79).</summary>
    public bool RequiresGovernanceReview { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Spec §77 — model governance metadata. Every cognitive component registers one.</summary>
public sealed record ModelGovernanceRecord
{
    public required string ModelId { get; init; }
    public required string Version { get; init; }
    public required string TrainingDataClass { get; init; }
    public required string FeatureSet { get; init; }
    public required string Purpose { get; init; }
    public required string Owner { get; init; }
    /// <summary>e.g. PROPOSED / APPROVED / DEPLOYED / RETIRED — material changes need governance (§79).</summary>
    public required string ApprovalState { get; init; }
    public DateTimeOffset? DeploymentDate { get; init; }
    public required string RiskClassification { get; init; }
    public string? DriftState { get; init; }
    public IReadOnlyDictionary<string, double> PerformanceMetrics { get; init; } =
        new Dictionary<string, double>();
}
