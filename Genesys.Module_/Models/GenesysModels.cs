namespace Genesys.Module.Models;

public sealed record GenesysRouteRequest
{
    public string CorrelationId { get; init; } = string.Empty;
    public string Channel { get; init; } = string.Empty;
    public string Intent { get; init; } = string.Empty;
    public string KoreId { get; init; } = string.Empty;
    public string Payload { get; init; } = "{}";
}

public sealed record GenesysRouteResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string TargetModule { get; init; } = string.Empty;
    public string TargetEndpoint { get; init; } = string.Empty;
    public string ResponseBody { get; init; } = string.Empty;
    public string? Error { get; init; }
}

public sealed record GenesysHealthResult
{
    public string Status { get; init; } = "healthy";
    public string Service { get; init; } = "Genesys.Module";
    public IReadOnlyList<string> IntegratedModules { get; init; } = Array.Empty<string>();
}

public sealed record GenesysOrchestrationRequest
{
    public string CorrelationId { get; init; } = string.Empty;
    public string WorkflowId { get; init; } = string.Empty;
    public IReadOnlyList<string> Steps { get; init; } = Array.Empty<string>();
    public string Payload { get; init; } = "{}";
}

public sealed record GenesysOrchestrationResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public IReadOnlyList<GenesysStepResult> Steps { get; init; } = Array.Empty<GenesysStepResult>();
    public string? Error { get; init; }
}

public sealed record GenesysStepResult
{
    public string Step { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty;
    public string Detail { get; init; } = string.Empty;
}
