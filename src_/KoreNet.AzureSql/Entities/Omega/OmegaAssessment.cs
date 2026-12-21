namespace KoreNet.AzureSql.Entities.Omega;

/// <summary>
/// The outcome of evaluating one dimension (C01–C16) for one capability.
/// </summary>
/// <remarks>
/// A PASS assessment must name the evidence root it ran over — a pass over
/// nothing is exactly the §0.12 failure this store exists to prevent.
/// </remarks>
public sealed class OmegaDimensionAssessment
{
    public long AssessmentPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>One of <see cref="OmegaDimension"/>, C01–C16.</summary>
    public string Dimension { get; set; } = null!;

    /// <summary>PASS, FAIL, NOT_EVALUATED or BLOCKED.</summary>
    public string Outcome { get; set; } = OmegaOutcome.NotEvaluated;

    /// <summary>SHA-256 evidence root the outcome was derived from. Required for PASS.</summary>
    public string? EvidenceRootSha256 { get; set; }

    public string EvaluatedBy { get; set; } = null!;
    public DateTimeOffset EvaluatedAt { get; set; }

    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public OmegaCapability Capability { get; set; } = null!;
}

/// <summary>
/// The outcome of evaluating one mandatory gate (G1–G8).
/// </summary>
/// <remarks>
/// Gates are ordered: a later gate cannot pass while an earlier one has not.
/// The engine writes results in order and refuses to evaluate G8 without a
/// signed certification record — there is no code path that marks G8 passed
/// from an assertion.
/// </remarks>
public sealed class OmegaGateResult
{
    public long GateResultPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>One of <see cref="OmegaGate"/>, G1–G8.</summary>
    public string Gate { get; set; } = null!;

    /// <summary>PASS, FAIL, NOT_EVALUATED or BLOCKED.</summary>
    public string Outcome { get; set; } = OmegaOutcome.NotEvaluated;

    /// <summary>SHA-256 evidence root the outcome was derived from. Required for PASS.</summary>
    public string? EvidenceRootSha256 { get; set; }

    /// <summary>The certification record that satisfied G8, where applicable.</summary>
    public long? CertificationRecordPk { get; set; }

    public string EvaluatedBy { get; set; } = null!;
    public DateTimeOffset EvaluatedAt { get; set; }

    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public OmegaCapability Capability { get; set; } = null!;
}
