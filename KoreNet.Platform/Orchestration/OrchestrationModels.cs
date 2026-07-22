using System.Text.Json.Nodes;

namespace KoreNet.Platform.Orchestration;

/// <summary>A single unit of work in an orchestration plan.</summary>
public sealed class OrchestrationStep
{
    public string Id { get; init; } = Guid.NewGuid().ToString("N")[..8];

    /// <summary>Tool id to execute (resolved from the Tool Hub at run time — never a URL).</summary>
    public required string Tool { get; init; }

    public JsonObject Parameters { get; init; } = new();

    /// <summary>Estimated cost hint for governance/optimisation.</summary>
    public decimal? EstimatedCost { get; init; }

    /// <summary>Number of retries on transient failure.</summary>
    public int MaxRetries { get; init; }

    /// <summary>Optional fallback tool id to try if this step fails.</summary>
    public string? FallbackTool { get; init; }
}

/// <summary>
/// A stage of steps. Steps within a stage run in parallel; stages run sequentially. This
/// gives sequential, parallel, chained, and mixed execution from one model.
/// </summary>
public sealed class OrchestrationStage
{
    public string Name { get; init; } = "stage";
    public required IReadOnlyList<OrchestrationStep> Steps { get; init; }
}

/// <summary>An orchestration plan. Orchestration logic lives here, never inside tools.</summary>
public sealed class OrchestrationPlan
{
    public string Id { get; init; } = Guid.NewGuid().ToString("D");
    public required string Name { get; init; }
    public required IReadOnlyList<OrchestrationStage> Stages { get; init; }
}

/// <summary>Overall status of an orchestration run.</summary>
public enum OrchestrationStatus
{
    Pending,
    Running,
    AwaitingApproval,
    Completed,
    Failed,
}

/// <summary>Result of a single step within a run.</summary>
public sealed class StepResult
{
    public required string StepId { get; init; }
    public required string Tool { get; init; }
    public required string Outcome { get; init; } // Executed | Denied | AwaitingApproval | Failed | Skipped
    public string? ApprovalId { get; init; }
    public double RiskScore { get; init; }
    public JsonNode? Output { get; init; }
    public string? ErrorCode { get; init; }
    public string? ErrorMessage { get; init; }
    public double DurationMs { get; init; }
    public bool UsedFallback { get; init; }
}

/// <summary>A tracked orchestration run.</summary>
public sealed class OrchestrationRun
{
    public string Id { get; init; } = Guid.NewGuid().ToString("D");
    public required string PlanId { get; init; }
    public required string PlanName { get; init; }
    public required string CorrelationId { get; init; }
    public string? TenantId { get; init; }
    public OrchestrationStatus Status { get; set; } = OrchestrationStatus.Pending;
    public List<StepResult> StepResults { get; } = new();
    public DateTimeOffset StartedUtc { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? CompletedUtc { get; set; }
    public List<string> PendingApprovals { get; } = new();
}
