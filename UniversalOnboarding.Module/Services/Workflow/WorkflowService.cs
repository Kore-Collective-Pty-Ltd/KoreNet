using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services.Workflow;

/// <summary>
/// Workflow host dispatcher (§34–§36): resolves the configured provider —
/// <c>WorkflowHost:Provider</c> = inprocess | durable-functions (default
/// inprocess) — and exposes the unified run surface. Unknown providers fail
/// closed.
/// </summary>
public class WorkflowService : IScopedService
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;
    private readonly IConfiguration _config;

    public WorkflowService(
        OnboardingDbContext db, OnboardingService onboarding,
        AuditFabric audit, IConfiguration config)
    {
        _db = db;
        _onboarding = onboarding;
        _audit = audit;
        _config = config;
    }

    public string Provider => _config["WorkflowHost:Provider"] ?? "inprocess";

    public IWorkflowHost Resolve() => Provider.ToLowerInvariant() switch
    {
        "inprocess" => new InProcessWorkflowHost(_db, _onboarding, _audit),
        "durable-functions" => new DurableFunctionsWorkflowHost(_config, _db, _audit),
        var other => throw new InvalidOperationException(
            $"Unknown WorkflowHost:Provider '{other}' — expected inprocess|durable-functions.")
    };

    public Task<WorkflowRunEntity> StartAsync(string onboardingId, string actor, CancellationToken ct = default)
        => Resolve().StartRunAsync(onboardingId, actor, ct);

    public Task<WorkflowRunEntity> SignalAsync(Guid runId, string signal, string actor, CancellationToken ct = default)
        => Resolve().SignalAsync(runId, signal, actor, ct);

    public Task<WorkflowRunEntity> StatusAsync(Guid runId, CancellationToken ct = default)
        => Resolve().StatusAsync(runId, ct);

    public Task<List<WorkflowRunEntity>> ListAsync(string onboardingId, CancellationToken ct = default)
        => Resolve().ListRunsAsync(onboardingId, ct);

    /// <summary>Replay — in-process host only; rebuilds run state from checkpoints.</summary>
    public async Task<WorkflowRunEntity> ReplayAsync(Guid runId, CancellationToken ct = default)
    {
        if (Resolve() is not InProcessWorkflowHost host)
            throw new InvalidOperationException("Replay is only supported on the inprocess host.");
        return await host.ReplayAsync(runId, ct);
    }

    /// <summary>Checkpoint log — in-process host only.</summary>
    public async Task<List<WorkflowCheckpointEntity>> CheckpointsAsync(Guid runId, CancellationToken ct = default)
    {
        if (Resolve() is not InProcessWorkflowHost host)
            throw new InvalidOperationException("Checkpoints are only exposed on the inprocess host.");
        return await host.CheckpointsAsync(runId, ct);
    }
}
