namespace KoreNet.Qgm.Domain;

/// <summary>
/// Spec §47 / §72 — every state shown in APIs or dashboards carries an explicit
/// epistemic classification. Cognitive (AI/ML) output can never be promoted past
/// <see cref="Predicted"/> — see <c>CognitiveInferenceClassifier</c>.
/// </summary>
public enum TruthClassification
{
    /// <summary>Established by authoritative evidence at the source of record.</summary>
    Authoritative,
    /// <summary>Directly observed by an authorised observer, single source.</summary>
    Observed,
    /// <summary>Observed and confirmed by at least one independent source.</summary>
    Corroborated,
    /// <summary>Related records agree across systems; not independently evidenced.</summary>
    Correlated,
    /// <summary>Inferred by deterministic rules from evidence.</summary>
    Inferred,
    /// <summary>AI/ML prediction. Never authoritative. Always labelled.</summary>
    Predicted,
    /// <summary>No information available.</summary>
    Unknown,
    /// <summary>Independent evidence items actively disagree.</summary>
    Contradicted
}
