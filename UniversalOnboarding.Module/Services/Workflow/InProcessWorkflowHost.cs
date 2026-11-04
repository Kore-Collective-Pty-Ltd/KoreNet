using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services.Workflow;

/// <summary>
/// In-process durable workflow host: runs and checkpoints live in MSSQL, so
/// durability is real — a checkpoint row is written BEFORE each step executes,
/// and <see cref="ReplayAsync"/> rebuilds run state purely from the log.
/// Signals of the form <c>transition:&lt;STATE&gt;</c> drive the onboarding FSM
/// through <see cref="OnboardingService.TransitionAsync"/> — guarded, audited.
/// </summary>
public class InProcessWorkflowHost : IWorkflowHost
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public string Host => "inprocess";

    public InProcessWorkflowHost(
        OnboardingDbContext db, OnboardingService onboarding, AuditFabric audit)
    {
        _db = db;
        _onboarding = onboarding;
        _audit = audit;
    }

    public async Task<WorkflowRunEntity> StartRunAsync(
        string onboardingId, string actor, CancellationToken ct)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var run = new WorkflowRunEntity
        {
            OnboardingId = app.OnboardingId,
            Host = Host,
            State = "RUNNING",
            CurrentStep = app.State,
            CorrelationId = $"WF-{Guid.NewGuid():N}",
            CreatedBy = actor
        };
        _db.Set<WorkflowRunEntity>().Add(run);

        await _audit.LogAsync("WorkflowRunStarted", actor, run.CorrelationId,
            onboardingId: app.OnboardingId, tenantId: app.CandidateTenantId,
            entityRef: $"workflow_runs:{run.RunId}",
            detailJson: JsonSerializer.Serialize(new { run.Host, app.State }), ct: ct);
        await _db.SaveChangesAsync(ct);
        return run;
    }

    public async Task<WorkflowRunEntity> SignalAsync(
        Guid runId, string signal, string actor, CancellationToken ct)
    {
        var run = await _db.Set<WorkflowRunEntity>()
            .FirstOrDefaultAsync(r => r.RunId == runId, ct)
            ?? throw new KeyNotFoundException($"Workflow run '{runId}' not found.");
        if (run.State is "COMPLETED" or "FAULTED" or "TERMINATED")
            throw new InvalidOperationException($"Run {runId} is {run.State} — terminal.");

        if (!signal.StartsWith("transition:", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException(
                $"Unknown signal '{signal}' — expected 'transition:<TARGET_STATE>'.");
        var target = signal["transition:".Length..];

        var app = await _onboarding.RequireAsync(run.OnboardingId, ct);
        var seq = await _db.Set<WorkflowCheckpointEntity>()
            .CountAsync(c => c.RunId == runId, ct) + 1;

        // Durable contract: checkpoint intent BEFORE executing the step.
        var checkpoint = new WorkflowCheckpointEntity
        {
            RunId = runId, Seq = seq, Signal = signal,
            ResultState = target, Outcome = "OK"
        };
        _db.Set<WorkflowCheckpointEntity>().Add(checkpoint);
        await _db.SaveChangesAsync(ct);

        try
        {
            await _onboarding.TransitionAsync(app, target, actor, $"workflow signal {signal}", ct);
        }
        catch (Exception ex)
        {
            checkpoint.Outcome = "FAILED";
            checkpoint.Error = ex.Message.Length > 1000 ? ex.Message[..1000] : ex.Message;
            run.State = "FAULTED";
            run.FaultReason = checkpoint.Error;
            run.UpdatedAt = DateTime.UtcNow;
            await _audit.LogAsync("WorkflowStepFailed", actor, run.CorrelationId,
                onboardingId: app.OnboardingId, entityRef: $"workflow_runs:{runId}",
                detailJson: JsonSerializer.Serialize(new { signal, seq, error = checkpoint.Error }), ct: ct);
            await _db.SaveChangesAsync(ct);
            throw;
        }

        run.CurrentStep = target;
        run.UpdatedAt = DateTime.UtcNow;
        if (target == "ACTIVE") run.State = "COMPLETED";
        else if (run.State == "RUNNING") run.State = "WAITING_SIGNAL";

        await _audit.LogAsync("WorkflowStepCompleted", actor, run.CorrelationId,
            onboardingId: app.OnboardingId, entityRef: $"workflow_runs:{runId}",
            detailJson: JsonSerializer.Serialize(new { signal, seq, target }), ct: ct);
        await _db.SaveChangesAsync(ct);
        return run;
    }

    /// <summary>
    /// Rebuild run state from the checkpoint log — proves durability: the
    /// current step is the last OK checkpoint's result; the run faults at the
    /// first FAILED checkpoint.
    /// </summary>
    public async Task<WorkflowRunEntity> ReplayAsync(Guid runId, CancellationToken ct)
    {
        var run = await StatusAsync(runId, ct);
        var checkpoints = await _db.Set<WorkflowCheckpointEntity>().AsNoTracking()
            .Where(c => c.RunId == runId).OrderBy(c => c.Seq).ToListAsync(ct);

        var failed = checkpoints.FirstOrDefault(c => c.Outcome == "FAILED");
        var lastOk = checkpoints.LastOrDefault(c => c.Outcome == "OK");
        if (failed is not null)
        {
            run.State = "FAULTED";
            run.FaultReason = failed.Error;
            run.CurrentStep = lastOk?.ResultState ?? run.CurrentStep;
        }
        else if (lastOk is not null)
        {
            run.CurrentStep = lastOk.ResultState;
            if (lastOk.ResultState == "ACTIVE") run.State = "COMPLETED";
        }
        run.UpdatedAt = DateTime.UtcNow;
        await _db.SaveChangesAsync(ct);
        return run;
    }

    public async Task<WorkflowRunEntity> StatusAsync(Guid runId, CancellationToken ct)
        => await _db.Set<WorkflowRunEntity>().AsNoTracking()
            .FirstOrDefaultAsync(r => r.RunId == runId, ct)
           ?? throw new KeyNotFoundException($"Workflow run '{runId}' not found.");

    public async Task<List<WorkflowCheckpointEntity>> CheckpointsAsync(Guid runId, CancellationToken ct)
        => await _db.Set<WorkflowCheckpointEntity>().AsNoTracking()
            .Where(c => c.RunId == runId).OrderBy(c => c.Seq).ToListAsync(ct);

    public Task<List<WorkflowRunEntity>> ListRunsAsync(string onboardingId, CancellationToken ct)
        => _db.Set<WorkflowRunEntity>().AsNoTracking()
            .Where(r => r.OnboardingId == onboardingId)
            .OrderByDescending(r => r.CreatedAt).ToListAsync(ct);
}
