namespace KoreNet.API.Services.Fleet;

public sealed class FleetSovereignStackMonitorReport
{
    public string CorrelationId { get; init; } = string.Empty;
    public string OverallStatus { get; init; } = "UNKNOWN";
    public bool FailClosed { get; init; } = true;
    public FleetCommunicationHealthReport? FleetComms { get; init; }
    public Ecosystem.EcosystemHealthReport? Ecosystem { get; init; }
    public IReadOnlyList<AgentManifestHealth> AgentManifests { get; init; } = Array.Empty<AgentManifestHealth>();
    public IReadOnlyList<FleetControlPlaneProbe> ControlPlanes { get; init; } = Array.Empty<FleetControlPlaneProbe>();
    public IReadOnlyList<FleetSovereignPersonaStatus> SovereignPersonas { get; init; } = Array.Empty<FleetSovereignPersonaStatus>();
    public int RegisteredAgents { get; init; }
    public int HeartbeatSeenAgents { get; init; }
    public DateTime Timestamp { get; init; } = DateTime.UtcNow;
}

public sealed class FleetControlPlaneProbe
{
    public string Id { get; init; } = string.Empty;
    public string Plane { get; init; } = string.Empty;
    public string Url { get; init; } = string.Empty;
    public bool Healthy { get; init; }
    public int? StatusCode { get; init; }
    public string Detail { get; init; } = string.Empty;
}

public sealed class FleetSovereignPersonaStatus
{
    public string Id { get; init; } = string.Empty;
    public string Tier { get; init; } = string.Empty;
    public bool Integrated { get; init; }
    public string Status { get; init; } = "pending";
}

public sealed class FleetSovereignStackOperationResult
{
    public string CorrelationId { get; init; } = string.Empty;
    public bool Success { get; init; }
    public string Operation { get; init; } = string.Empty;
    public IReadOnlyList<string> Targets { get; init; } = Array.Empty<string>();
    public int TargetsProcessed { get; init; }
    public int TargetsSucceeded { get; init; }
    public FleetSovereignStackMonitorReport? Monitor { get; init; }
    public object? Details { get; init; }
    public DateTime CompletedAt { get; init; } = DateTime.UtcNow;
}

public sealed class FleetSovereignStackRequest
{
    public string? CorrelationId { get; set; }
    public string? EntityId { get; set; }
    public bool IncludeOmegaOrchestration { get; set; } = true;
    public bool IncludeControlPlanes { get; set; } = true;
    public bool IncludeCopilotAgents { get; set; } = true;
    public bool FailClosed { get; set; } = true;
    public bool GodmodeEternal { get; set; } = true;
}

public interface IFleetSovereignStackOrchestrationService
{
    Task<FleetSovereignStackMonitorReport> MonitorAsync(FleetSovereignStackRequest request, CancellationToken ct = default);
    Task<FleetSovereignStackOperationResult> ValidateAsync(FleetSovereignStackRequest request, CancellationToken ct = default);
    Task<FleetSovereignStackOperationResult> CrossIntegrateAsync(FleetSovereignStackRequest request, CancellationToken ct = default);
    Task<FleetSovereignStackOperationResult> OrchestrateAsync(FleetSovereignStackRequest request, CancellationToken ct = default);
    Task<FleetSovereignStackOperationResult> DeployAsync(FleetSovereignStackRequest request, CancellationToken ct = default);
}
