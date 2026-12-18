namespace KoreNet.AzureSql.Entities.Omega;

/// <summary>
/// A remediation work item generated from a failed certification requirement
/// (directive §7).
/// </summary>
/// <remarks>
/// The item records the root cause, not just the symptom — redeploying a failing
/// component without root-cause analysis is the failure mode this exists to
/// block, so <see cref="RootCause"/> is required before the item can leave OPEN.
/// </remarks>
public sealed class OmegaRemediationWorkItem
{
    public long WorkItemPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>The dimension or gate that failed.</summary>
    public string FailureRef { get; set; } = null!;

    /// <summary>Missing or defective component identified by gap analysis.</summary>
    public string Component { get; set; } = null!;

    public string? RootCause { get; set; }

    /// <summary>OPEN, IN_PROGRESS, UNDER_REVIEW, DEPLOYED, VERIFIED or CLOSED.</summary>
    public string Status { get; set; } = OmegaWorkItemStatus.Open;

    /// <summary>Authorised engineering agent or team the item is assigned to.</summary>
    public string? Assignee { get; set; }

    public string CorrelationId { get; set; } = null!;
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset UpdatedAt { get; set; }
    public string? Detail { get; set; }

    public OmegaCapability Capability { get; set; } = null!;
}

/// <summary>
/// A material-change drift signal (directive §8).
/// </summary>
/// <remarks>
/// An unresolved CRITICAL signal suspends a certified capability — the engine
/// derives CERTIFICATION_SUSPENDED and writes the history row itself, so a
/// stale certification cannot quietly stand on expired evidence.
/// </remarks>
public sealed class OmegaDriftSignal
{
    public long DriftPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>One of <see cref="OmegaDriftType"/>.</summary>
    public string SignalType { get; set; } = null!;

    /// <summary>CRITICAL, HIGH, MEDIUM or LOW.</summary>
    public string Severity { get; set; } = null!;

    public string Source { get; set; } = null!;
    public DateTimeOffset DetectedAt { get; set; }
    public DateTimeOffset? ResolvedAt { get; set; }
    public string? Resolution { get; set; }

    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public OmegaCapability Capability { get; set; } = null!;
}

/// <summary>
/// Governance-controlled scorecard weights (directive §10).
/// </summary>
/// <remarks>
/// One row per scorecard group; rows for the same <see cref="WeightSet"/> must
/// sum to 1.0, enforced at write time by the service and checked by constraint
/// for the set total. Changing weights is a governance action — the writer is
/// recorded on every row.
/// </remarks>
public sealed class OmegaScorecardWeight
{
    public long WeightPk { get; set; }

    /// <summary>The weight-set name — OMEGA for the 20/20 matrix.</summary>
    public string WeightSet { get; set; } = null!;

    /// <summary>Scorecard group — IMPLEMENTATION, INTEGRATION, SECURITY, FUNCTIONAL,
    /// PRODUCTION_RUNTIME, RESILIENCE, OPERATIONAL_READINESS, INDEPENDENT_AUDIT.</summary>
    public string Group { get; set; } = null!;

    /// <summary>0..1. The groups in a set sum to 1.0.</summary>
    public decimal Weight { get; set; }

    /// <summary>JSON array of dimensions (C01–C16) this group covers.</summary>
    public string Dimensions { get; set; } = "[]";

    public string UpdatedBy { get; set; } = null!;
    public DateTimeOffset UpdatedAt { get; set; }
}
