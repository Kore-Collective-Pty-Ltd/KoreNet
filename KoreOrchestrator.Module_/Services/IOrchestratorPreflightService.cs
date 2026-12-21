namespace KoreOrchestrator.Module.Services;

/// <summary>
/// Orchestrator preflight and postflight chain.
/// Chain order: Praetor → Aegis → KoreNation → Sentinel → LICK gate → (execute) → OmniView drift gate → Veritas VNO.
/// Every step is fail-closed. Any failure halts the chain and emits a control-plane event.
/// </summary>
public interface IOrchestratorPreflightService
{
    /// <summary>
    /// Run the full preflight chain before any settlement or orchestration step.
    /// Returns a <see cref="PreflightResult"/> — callers MUST check IsApproved before proceeding.
    /// </summary>
    Task<PreflightResult> RunPreflightAsync(PreflightContext context, CancellationToken ct = default);

    /// <summary>
    /// Run the postflight chain after a settlement step completes.
    /// Checks OmniView drift gate then requests a Veritas VNO proof.
    /// </summary>
    Task<PostflightResult> RunPostflightAsync(PostflightContext context, CancellationToken ct = default);
}

public sealed record PreflightContext
{
    public required string CorrelationId { get; init; }
    public required string Actor { get; init; }
    public required string Intent { get; init; }
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];
    public string? PraetorEnvelopeJson { get; init; }
}

public sealed record PreflightResult
{
    public bool IsApproved { get; init; }
    public string? FailureStep { get; init; }
    public string? FailureReason { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public IReadOnlyList<string> CompletedSteps { get; init; } = [];
}

public sealed record PostflightContext
{
    public required string CorrelationId { get; init; }
    public required string SubjectHash { get; init; }
    public required string Source { get; init; }
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];
}

public sealed record PostflightResult
{
    public bool IsClean { get; init; }
    public string? VnoProofId { get; init; }
    public string? DivergenceProofId { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
}
