namespace KoreNet.Ops.Domain.Interfaces;

public interface IKoreOrchestratorClient
{
    Task<WorkflowHandle> CreateWorkflowAsync(string workflowName, string correlationId, CancellationToken ct = default);
    Task<StepToken> RequestStepTokenAsync(string workflowId, string stepName, CancellationToken ct = default);
    Task ReportStepResultAsync(string workflowId, string stepName, StepResult result, CancellationToken ct = default);
    Task ReportStateAsync(string workflowId, string state, string? detail = null, CancellationToken ct = default);
    Task<bool> HealthCheckAsync(CancellationToken ct = default);
}

public sealed class WorkflowHandle
{
    public required string WorkflowId { get; init; }
    public required string WorkflowName { get; init; }
    public required string CorrelationId { get; init; }
    public required DateTimeOffset CreatedAt { get; init; }
}

public sealed class StepToken
{
    public required string Token { get; init; }
    public required string WorkflowId { get; init; }
    public required string StepName { get; init; }
    public required DateTimeOffset IssuedAt { get; init; }
    public required DateTimeOffset ExpiresAt { get; init; }
    public bool IsExpired => DateTimeOffset.UtcNow >= ExpiresAt;
}

public sealed class StepResult
{
    public required bool Success { get; init; }
    public required string StepName { get; init; }
    public string? ErrorCode { get; init; }
    public string? ErrorDetail { get; init; }
    public Dictionary<string, string> Metadata { get; init; } = new();
}
