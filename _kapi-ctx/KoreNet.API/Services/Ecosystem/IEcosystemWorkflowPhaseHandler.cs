using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Vault;

namespace KoreNet.API.Services.Ecosystem;

/// <summary>
/// Executes sovereign/vault ecosystem orchestration phases for BPM workflow steps.
/// Calls fleet/apex/vault primitives directly to avoid BPM re-entry loops.
/// </summary>
public interface IEcosystemWorkflowPhaseHandler
{
    Task<EcosystemPhaseResult> ExecutePhaseAsync(
        string phase,
        string ecosystemId,
        string correlationId,
        CancellationToken ct = default);
}

public sealed class EcosystemPhaseResult
{
    public string Phase { get; init; } = "";
    public bool Success { get; init; }
    public object? Payload { get; init; }
    public string? Error { get; init; }
}
