namespace KoreNet.API.Services.Ecosystem;

/// <summary>
/// Bridges the KoreNet workflow engine (BPM) with sovereign/vault ecosystem orchestration.
/// Publishes phase steps to Service Bus and records audit events; does not bypass PNR or runbooks.
/// </summary>
public interface IEcosystemBpmWorkflowAdapter
{
    Task<BpmWorkflowStartResult> StartOrchestrationWorkflowAsync(
        string ecosystemId,
        string correlationId,
        IReadOnlyList<string> phases,
        CancellationToken ct = default);

    Task<BpmWorkflowStartResult> StartCrossIntegrationWorkflowAsync(
        string ecosystemId,
        string correlationId,
        IReadOnlyList<string> targets,
        CancellationToken ct = default);

    Task<BpmWorkflowMonitorResult> AttachMonitoringAsync(
        string correlationId,
        string? workflowId,
        CancellationToken ct = default);

    Task<BpmWorkflowStartResult> StartTreasuryReleaseWorkflowAsync(
        string vaultId,
        string paymentId,
        string uetr,
        string correlationId,
        CancellationToken ct = default);
}

public sealed class BpmWorkflowStartResult
{
    public bool Started { get; init; }
    public string? WorkflowId { get; init; }
    public string WorkflowType { get; init; } = "";
    public IReadOnlyList<string> Phases { get; init; } = Array.Empty<string>();
    public object? GodModeScan { get; init; }
    public string? Error { get; init; }
}

public sealed class BpmWorkflowMonitorResult
{
    public string CorrelationId { get; init; } = "";
    public string? WorkflowId { get; init; }
    public string? WorkflowStatus { get; init; }
    public object? GodModeScan { get; init; }
    public int ActiveWorkflowCount { get; init; }
}
