namespace KoreNet.Qgm.Domain;

/// <summary>
/// Spec §33 — convergence verdicts. Convergence is agreement between independent
/// states; it is NOT finality (§85) and NOT unification (§31).
/// </summary>
public enum ConvergenceState
{
    Converged,
    PartiallyConverged,
    Divergent,
    Contradicted,
    Stale,
    RequiresReobservation,
    RequiresReattestation
}

/// <summary>Spec §33 — the convergence domains evaluated for a KoreID.</summary>
public enum ConvergenceDomain
{
    Identity,
    Trust,
    Presence,
    Observation,
    Authority,
    Monetary,
    Ledger,
    Settlement,
    Topology,
    Temporal,
    Evidence
}

/// <summary>A per-domain convergence verdict with the reason code.</summary>
public sealed record DomainConvergenceVerdict
{
    public required ConvergenceDomain Domain { get; init; }
    public required ConvergenceState State { get; init; }
    public string? Reason { get; init; }
    public IReadOnlyList<string> EvidenceRefs { get; init; } = Array.Empty<string>();
}

/// <summary>
/// Spec §41 — the signed convergence verdict for a KoreID at a point in time.
/// Issued by <c>KoreConvergenceEngine</c>; lists per-domain verdicts and the
/// contradictions found.
/// </summary>
public sealed record KoreConvergenceCertificate
{
    public required string KoreId { get; init; }
    public required ConvergenceState ConvergenceState { get; init; }
    public required IReadOnlyDictionary<ConvergenceDomain, DomainConvergenceVerdict> Verdicts
    { get; init; }
    public IReadOnlyList<string> EvidenceRefs { get; init; } = Array.Empty<string>();
    public IReadOnlyList<string> Contradictions { get; init; } = Array.Empty<string>();
    public required string PolicyVersion { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public IReadOnlyList<string> Signatures { get; init; } = Array.Empty<string>();
}
