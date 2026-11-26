using System.Text.Json.Nodes;
using Elsa.Extensions;
using Elsa.Workflows;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Data;
using KoreWorkflow.Fabric.Services;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Workflows;

public sealed record FabricGateStimulus(string GateId);

public sealed record FabricDeadLetterStimulus(string DeadLetterId);

internal static class ActivityRun
{
    private const string RunIdProperty = "kwf:RunId";

    /// <summary>Workflow input is only present on the first burst, so the run id is pinned into persisted workflow properties.</summary>
    public static Guid RunId(ActivityExecutionContext context)
    {
        var properties = context.WorkflowExecutionContext.Properties;
        if (properties.TryGetValue(RunIdProperty, out var pinned) && pinned is not null)
        {
            return Guid.Parse(pinned.ToString()!);
        }
        var id = Guid.Parse(context.WorkflowInput[GovernedActionWorkflow.RunIdInput].ToString()!);
        properties[RunIdProperty] = id.ToString("D");
        return id;
    }

    public static bool IsTerminal(RunStatus status) =>
        status is RunStatus.Rejected or RunStatus.Cancelled or RunStatus.Abandoned or RunStatus.Succeeded;
}

/// <summary>Suspends the workflow on a durable approval or signing gate until quorum or rejection.</summary>
public sealed class FabricGate : Activity
{
    public GateKind Kind { get; set; }

    protected override async ValueTask ExecuteAsync(ActivityExecutionContext context)
    {
        using var scope = context.GetRequiredService<IServiceScopeFactory>().CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var audit = scope.ServiceProvider.GetRequiredService<AuditLog>();
        var registry = scope.ServiceProvider.GetRequiredService<FabricActionRegistry>();
        var clock = scope.ServiceProvider.GetRequiredService<TimeProvider>();
        var ct = context.CancellationToken;

        await using var tx = await db.Database.BeginTransactionAsync(ct);
        var run = await db.Runs.FirstAsync(r => r.Id == ActivityRun.RunId(context), ct);
        if (run.ElsaInstanceId is null)
        {
            run.ElsaInstanceId = context.WorkflowExecutionContext.Id;
        }
        var descriptor = registry.Find(run.ActionKey)?.Descriptor;
        var required = descriptor is null ? 1 : Kind == GateKind.Signing ? descriptor.RequiredSignatures : descriptor.RequiredApprovals;
        if (ActivityRun.IsTerminal(run.Status) || required == 0)
        {
            await db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);
            await context.CompleteActivityAsync();
            return;
        }

        var gate = new GateRequest
        {
            Id = Guid.NewGuid(),
            RunId = run.Id,
            TenantId = run.TenantId,
            Kind = Kind,
            Status = GateStatus.Open,
            RequiredCount = required,
            RequiredRole = Kind == GateKind.Signing ? descriptor!.SignerRole : descriptor!.ApproverRole,
            PayloadDigest = Digest.Of(new JsonObject
            {
                ["runId"] = run.Id.ToString("D"),
                ["actionKey"] = run.ActionKey,
                ["version"] = run.ActionVersion,
                ["parametersDigest"] = run.ParametersDigest,
            }),
            CreatedAt = clock.GetUtcNow(),
        };
        var bookmark = context.CreateBookmark(new FabricGateStimulus(gate.Id.ToString("D")), OnDecidedAsync);
        gate.BookmarkId = bookmark.Id;
        db.Gates.Add(gate);
        run.Status = Kind == GateKind.Signing ? RunStatus.AwaitingSignature : RunStatus.AwaitingApproval;
        run.UpdatedAt = gate.CreatedAt;
        await audit.RecordAsync(run.TenantId, run.Id, "system", $"workflow.gate.{(Kind == GateKind.Signing ? "signature" : "approval")}.requested",
            new { gateId = gate.Id, gate.RequiredCount, gate.RequiredRole, gate.PayloadDigest }, run.CorrelationId, ct);
        await db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);
    }

    private static async ValueTask OnDecidedAsync(ActivityExecutionContext context) => await context.CompleteActivityAsync();
}

/// <summary>
/// Executes the registered action at most once per run with bounded exponential-backoff retries. On
/// exhaustion or a permanent failure the run is dead-lettered and the workflow waits for an operator to
/// retry or discard it.
/// </summary>
public sealed class ExecuteFabricAction : Activity
{
    protected override ValueTask ExecuteAsync(ActivityExecutionContext context) => RunAttemptsAsync(context);

    private static async ValueTask RunAttemptsAsync(ActivityExecutionContext context)
    {
        using var scope = context.GetRequiredService<IServiceScopeFactory>().CreateScope();
        var sp = scope.ServiceProvider;
        var db = sp.GetRequiredService<FabricDbContext>();
        var audit = sp.GetRequiredService<AuditLog>();
        var registry = sp.GetRequiredService<FabricActionRegistry>();
        var clock = sp.GetRequiredService<TimeProvider>();
        var ct = context.CancellationToken;

        var run = await db.Runs.FirstAsync(r => r.Id == ActivityRun.RunId(context), ct);
        if (ActivityRun.IsTerminal(run.Status))
        {
            await context.CompleteActivityAsync();
            return;
        }
        var action = registry.Find(run.ActionKey);
        var enabled = await db.Actions.AsNoTracking().AnyAsync(a => a.Key == run.ActionKey && a.Enabled, ct);

        await using (var tx = await db.Database.BeginTransactionAsync(ct))
        {
            run.Status = RunStatus.Executing;
            run.UpdatedAt = clock.GetUtcNow();
            await audit.RecordAsync(run.TenantId, run.Id, "system", "workflow.action.executing", new { run.ActionKey }, run.CorrelationId, ct);
            await db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);
        }

        FabricActionResult? result = null;
        if (action is null || !enabled)
        {
            result = FabricActionResult.Permanent(action is null ? "action no longer registered" : "action disabled in registry");
        }
        else
        {
            var d = action.Descriptor;
            for (var i = 0; i < d.MaxAttempts; i++)
            {
                var attempt = new ActionAttempt { RunId = run.Id, AttemptNumber = ++run.AttemptCount, StartedAt = clock.GetUtcNow() };
                db.Attempts.Add(attempt);
                await db.SaveChangesAsync(ct);
                try
                {
                    result = await action.ExecuteAsync(new FabricActionContext
                    {
                        RunId = run.Id,
                        TenantId = run.TenantId,
                        CorrelationId = run.CorrelationId,
                        InitiatedBy = run.InitiatedBy,
                        Attempt = attempt.AttemptNumber,
                        Parameters = RunService.ParseParameters(run),
                        Services = sp,
                    }, ct);
                }
                catch (FabricActionException ex)
                {
                    result = ex.Permanent ? FabricActionResult.Permanent(ex.Message) : FabricActionResult.Transient(ex.Message);
                }
                catch (Exception ex) when (ex is not OperationCanceledException)
                {
                    result = FabricActionResult.Transient(ex.GetType().Name + ": " + ex.Message);
                }
                attempt.FinishedAt = clock.GetUtcNow();
                attempt.Outcome = result.Outcome.ToString();
                attempt.Error = result.Error;
                await db.SaveChangesAsync(ct);
                if (result.Outcome != FabricActionOutcome.TransientFailure)
                {
                    break;
                }
                if (i + 1 < d.MaxAttempts)
                {
                    await Task.Delay(d.InitialBackoff * Math.Pow(2, i), clock, ct);
                }
            }
        }

        await using var final = await db.Database.BeginTransactionAsync(ct);
        var now = clock.GetUtcNow();
        if (result!.Outcome == FabricActionOutcome.Succeeded)
        {
            run.Status = RunStatus.Succeeded;
            run.ResultJson = result.Output?.ToJsonString();
            run.LastError = null;
            run.CompletedAt = now;
            run.UpdatedAt = now;
            await audit.RecordAsync(run.TenantId, run.Id, "system", "workflow.action.succeeded",
                new { run.ActionKey, attempts = run.AttemptCount, output = result.Output }, run.CorrelationId, ct);
            await db.SaveChangesAsync(ct);
            await final.CommitAsync(ct);
            await context.CompleteActivityAsync();
            return;
        }

        var dl = new DeadLetter
        {
            Id = Guid.NewGuid(),
            RunId = run.Id,
            TenantId = run.TenantId,
            ActionKey = run.ActionKey,
            Status = DeadLetterStatus.Open,
            Error = result.Error ?? "unknown failure",
            Attempts = run.AttemptCount,
            CreatedAt = now,
        };
        dl.BookmarkId = context.CreateBookmark(new FabricDeadLetterStimulus(dl.Id.ToString("D")), OnOperatorResolvedAsync).Id;
        db.DeadLetters.Add(dl);
        run.Status = RunStatus.DeadLettered;
        run.LastError = dl.Error;
        run.UpdatedAt = now;
        await audit.RecordAsync(run.TenantId, run.Id, "system", "workflow.action.dead-lettered",
            new { deadLetterId = dl.Id, run.ActionKey, dl.Error, dl.Attempts, permanent = result.Outcome == FabricActionOutcome.PermanentFailure },
            run.CorrelationId, ct);
        await db.SaveChangesAsync(ct);
        await final.CommitAsync(ct);
    }

    private static async ValueTask OnOperatorResolvedAsync(ActivityExecutionContext context)
    {
        using var scope = context.GetRequiredService<IServiceScopeFactory>().CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        var run = await db.Runs.AsNoTracking().FirstAsync(r => r.Id == ActivityRun.RunId(context), context.CancellationToken);
        if (run.Status == RunStatus.Executing)
        {
            await RunAttemptsAsync(context);
            return;
        }
        await context.CompleteActivityAsync();
    }
}
