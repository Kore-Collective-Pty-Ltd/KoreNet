namespace KoreNet.OmegaEngine.Cascades;

/// <summary>
/// Default stage handler: executes nothing and reports success — the
/// orchestration plumbing is exercised end-to-end (ordering, dedup, retries,
/// approval gates, dead-letter, compensation, audit) while domain handlers
/// are wired in per family. It never touches financial state; a production
/// family without a real handler must not run on this one.
/// </summary>
public sealed class AuditOnlyStageHandler : ICascadeStageHandler
{
    public Task<StageOutcome> ExecuteAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct) =>
        Task.FromResult(new StageOutcome(true, $"audit-only execution of {stage.StageId}"));

    public Task CompensateAsync(CascadeStage stage, CascadeEvent evt, CancellationToken ct) =>
        Task.CompletedTask;
}
