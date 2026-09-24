using System.ComponentModel.DataAnnotations;

namespace LIFE.Orchestrator.Models;

/// <summary>
/// A sovereign L.I.F.E request — the entry point for a full-stack financial, identity,
/// governance, human, or geopolitical operation routed through the L.I.F.E lane.
/// </summary>
public sealed record LifeRequest
{
    [Required] public string RequestId { get; init; } = string.Empty;

    /// <summary>
    /// The lane determines which pipeline the request traverses:
    /// IDENTITY | SETTLEMENT | GOVERNANCE | HEALTHCARE | EDUCATION | TREATY | UBI | SOVEREIGN_GLOBAL
    /// </summary>
    [Required] public string Lane { get; init; } = string.Empty;

    /// <summary>Originating sovereign nation or KoreNet entity code.</summary>
    [Required] public string OriginCode { get; init; } = string.Empty;

    /// <summary>Target sovereign nation or KoreNet entity code. May equal OriginCode for domestic ops.</summary>
    [Required] public string TargetCode { get; init; } = string.Empty;

    /// <summary>Freeform JSON payload forwarded to the lane's downstream module.</summary>
    public string Payload { get; init; } = "{}";

    /// <summary>Risk classification supplied by BRYAN.Module. Injected by orchestrator if absent.</summary>
    public string? RiskBand { get; init; }

    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset ReceivedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Full lane execution result returned after the L.I.F.E pipeline completes.</summary>
public sealed record LaneRoutingResult
{
    public string RequestId { get; init; } = string.Empty;
    public string Lane { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public string FinalStatus { get; init; } = string.Empty; // ROUTED | BLOCKED | FAILED | AUDITED
    public IReadOnlyList<LaneStepResult> Steps { get; init; } = Array.Empty<LaneStepResult>();
    public DateTimeOffset RoutedAt { get; init; } = DateTimeOffset.UtcNow;
    public string? FailReason { get; init; }
}

/// <summary>Result from a single step in the L.I.F.E lane pipeline.</summary>
public sealed record LaneStepResult
{
    public string StepName { get; init; } = string.Empty;
    public string Module { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty; // OK | SKIPPED | BLOCKED | ERROR
    public string? Detail { get; init; }
    public DateTimeOffset ExecutedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Snapshot of a lane's current health and throughput.</summary>
public sealed record LaneStatus
{
    public string Lane { get; init; } = string.Empty;
    public long TotalRequests { get; init; }
    public long RoutedRequests { get; init; }
    public long BlockedRequests { get; init; }
    public long FailedRequests { get; init; }
    public DateTimeOffset AsAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>L.I.F.E fleet summary — aggregate health across all lanes.</summary>
public sealed record LifeFleetSummary
{
    public IReadOnlyList<LaneStatus> Lanes { get; init; } = Array.Empty<LaneStatus>();
    public long TotalRequests { get; init; }
    public long TotalRouted { get; init; }
    public long TotalBlocked { get; init; }
    public DateTimeOffset AsAt { get; init; } = DateTimeOffset.UtcNow;
}
