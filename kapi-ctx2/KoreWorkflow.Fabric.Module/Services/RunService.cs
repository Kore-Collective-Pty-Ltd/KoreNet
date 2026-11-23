using System.Text.Json;
using System.Text.Json.Nodes;
using Elsa.Common.Models;
using Elsa.Workflows.Models;
using Elsa.Workflows.Runtime;
using Elsa.Workflows.Runtime.Messages;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Data;
using KoreWorkflow.Fabric.Security;
using KoreWorkflow.Fabric.Workflows;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Services;

public sealed record FabricError(int Status, string Code, string Detail);

public sealed record StartRunRequest(string ActionKey, JsonObject? Parameters, string? Reason);

public sealed record DecisionRequest(bool Approve, string? Comment, string? SignerKeyId, string? Signature);

public sealed class RunService(
    FabricDbContext db,
    FabricActionRegistry registry,
    AuditLog audit,
    IWorkflowRuntime runtime,
    IBookmarkResumer resumer,
    TimeProvider clock,
    ILogger<RunService> log)
{
    public async Task<(WorkflowRun? Run, bool Replayed, FabricError? Error)> StartAsync(
        FabricActor actor, StartRunRequest request, string idempotencyKey, string correlationId, CancellationToken ct)
    {
        var action = registry.Find(request.ActionKey);
        var registration = await db.Actions.AsNoTracking().FirstOrDefaultAsync(a => a.Key == request.ActionKey, ct);
        if (action is null || registration is null)
        {
            return (null, false, new FabricError(404, "action_not_found", $"no registered action '{request.ActionKey}'"));
        }
        if (!registration.Enabled)
        {
            return (null, false, new FabricError(409, "action_disabled", "action is disabled in the registry"));
        }
        var d = action.Descriptor;
        if (!actor.Has(d.InitiatorRole))
        {
            return (null, false, new FabricError(403, "forbidden", $"role '{d.InitiatorRole}' required to start this action"));
        }
        var (parameters, paramError) = FabricActionRegistry.ValidateParameters(d, request.Parameters);
        if (parameters is null)
        {
            return (null, false, new FabricError(400, "invalid_parameters", paramError!));
        }

        var parametersDigest = Digest.Of(parameters);
        var requestDigest = Digest.Of(new JsonObject
        {
            ["actionKey"] = d.Key,
            ["version"] = d.Version,
            ["parameters"] = parameters.DeepClone(),
            ["reason"] = request.Reason,
        });

        await using var tx = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, ct);
        var existing = await db.IdempotencyRecords.FirstOrDefaultAsync(r => r.TenantId == actor.TenantId && r.Key == idempotencyKey, ct);
        if (existing is not null)
        {
            if (existing.RequestDigest != requestDigest)
            {
                return (null, false, new FabricError(409, "idempotency_conflict", "Idempotency-Key was already used with a different request"));
            }
            var prior = await db.Runs.AsNoTracking().FirstAsync(r => r.Id == existing.RunId, ct);
            return (prior, true, null);
        }

        var now = clock.GetUtcNow();
        var run = new WorkflowRun
        {
            Id = Guid.NewGuid(),
            TenantId = actor.TenantId,
            ActionKey = d.Key,
            ActionVersion = d.Version,
            Status = RunStatus.Pending,
            CorrelationId = correlationId,
            IdempotencyKey = idempotencyKey,
            InitiatedBy = actor.Id,
            ParametersJson = parameters.ToJsonString(),
            ParametersDigest = parametersDigest,
            Reason = request.Reason,
            CreatedAt = now,
            UpdatedAt = now,
        };
        db.Runs.Add(run);
        db.IdempotencyRecords.Add(new IdempotencyRecord
        {
            TenantId = actor.TenantId,
            Key = idempotencyKey,
            RequestDigest = requestDigest,
            RunId = run.Id,
            CreatedAt = now,
        });
        await audit.RecordAsync(run.TenantId, run.Id, actor.Id, "workflow.run.created",
            new { run.ActionKey, run.ActionVersion, run.ParametersDigest, run.Reason, d.RequiredApprovals, d.RequiredSignatures }, correlationId, ct);
        await db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        try
        {
            var client = await runtime.CreateClientAsync(ct);
            await client.CreateAndRunInstanceAsync(new CreateAndRunWorkflowInstanceRequest
            {
                WorkflowDefinitionHandle = WorkflowDefinitionHandle.ByDefinitionId(GovernedActionWorkflow.DefinitionId, VersionOptions.Published),
                CorrelationId = correlationId,
                Input = new Dictionary<string, object> { [GovernedActionWorkflow.RunIdInput] = run.Id.ToString("D") },
            }, ct);
        }
        catch (Exception ex)
        {
            log.LogError(ex, "Workflow start failed for run {RunId}", run.Id);
            await using var failTx = await db.Database.BeginTransactionAsync(ct);
            var tracked = await db.Runs.FirstAsync(r => r.Id == run.Id, ct);
            tracked.LastError = "workflow engine failed to start the run";
            tracked.UpdatedAt = clock.GetUtcNow();
            await audit.RecordAsync(run.TenantId, run.Id, "system", "workflow.run.start.failed", new { error = ex.GetType().Name }, correlationId, ct);
            await db.SaveChangesAsync(ct);
            await failTx.CommitAsync(ct);
        }

        db.ChangeTracker.Clear();
        return (await db.Runs.AsNoTracking().FirstAsync(r => r.Id == run.Id, ct), false, null);
    }

    public async Task<FabricError?> DecideAsync(FabricActor actor, Guid gateId, DecisionRequest request, string correlationId, CancellationToken ct)
    {
        await using var tx = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, ct);
        var gate = await db.Gates.FirstOrDefaultAsync(g => g.Id == gateId && g.TenantId == actor.TenantId, ct);
        if (gate is null)
        {
            return new FabricError(404, "gate_not_found", "gate not found");
        }
        if (gate.Status != GateStatus.Open)
        {
            return new FabricError(409, "gate_closed", $"gate is {gate.Status}");
        }
        if (!actor.Has(gate.RequiredRole))
        {
            return new FabricError(403, "forbidden", $"role '{gate.RequiredRole}' required");
        }
        var run = await db.Runs.FirstAsync(r => r.Id == gate.RunId, ct);
        if (string.Equals(run.InitiatedBy, actor.Id, StringComparison.OrdinalIgnoreCase))
        {
            return new FabricError(403, "separation_of_duties", "the initiator cannot decide their own run");
        }
        if (await db.GateDecisions.AnyAsync(x => x.GateId == gate.Id && x.Actor == actor.Id, ct))
        {
            return new FabricError(409, "already_decided", "this actor already recorded a decision on the gate");
        }

        string? keyId = null;
        if (gate.Kind == GateKind.Signing && request.Approve)
        {
            if (string.IsNullOrWhiteSpace(request.SignerKeyId) || string.IsNullOrWhiteSpace(request.Signature))
            {
                return new FabricError(400, "signature_required", "signing gates require signerKeyId and signature");
            }
            var key = await db.SignerKeys.AsNoTracking().FirstOrDefaultAsync(k => k.Id == request.SignerKeyId, ct);
            if (key is null || !key.Active || key.RevokedAt is not null || key.Owner != actor.Id || key.TenantId != actor.TenantId)
            {
                return new FabricError(403, "signer_key_invalid", "signer key is not active for this actor");
            }
            if (!SignatureVerifier.Verify(key.PublicKeySpki, gate.Id, gate.PayloadDigest, request.Signature))
            {
                return new FabricError(400, "signature_invalid", "signature does not verify against the gate payload digest");
            }
            keyId = key.Id;
        }

        var now = clock.GetUtcNow();
        db.GateDecisions.Add(new GateDecision
        {
            Id = Guid.NewGuid(),
            GateId = gate.Id,
            Actor = actor.Id,
            Approved = request.Approve,
            Comment = request.Comment,
            SignerKeyId = keyId,
            Signature = keyId is null ? null : request.Signature,
            DecidedAt = now,
        });
        var approvals = await db.GateDecisions.CountAsync(x => x.GateId == gate.Id && x.Approved, ct) + (request.Approve ? 1 : 0);
        var resume = false;
        if (!request.Approve)
        {
            gate.Status = GateStatus.Rejected;
            gate.ClosedAt = now;
            run.Status = RunStatus.Rejected;
            run.CompletedAt = now;
            resume = true;
        }
        else if (approvals >= gate.RequiredCount)
        {
            gate.Status = GateStatus.Satisfied;
            gate.ClosedAt = now;
            resume = true;
        }
        run.UpdatedAt = now;
        var kind = gate.Kind == GateKind.Signing ? "signature" : "approval";
        await audit.RecordAsync(run.TenantId, run.Id, actor.Id, $"workflow.gate.{kind}.{(request.Approve ? "granted" : "rejected")}",
            new { gateId = gate.Id, gate.Kind, approvals, gate.RequiredCount, signerKeyId = keyId, request.Comment }, correlationId, ct);
        await db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        if (resume)
        {
            await ResumeAsync(run.ElsaInstanceId, gate.BookmarkId, ct);
        }
        return null;
    }

    public async Task<FabricError?> ResolveDeadLetterAsync(FabricActor actor, Guid deadLetterId, bool retry, string correlationId, CancellationToken ct)
    {
        if (!actor.Has(FabricRoles.Admin))
        {
            return new FabricError(403, "forbidden", $"role '{FabricRoles.Admin}' required");
        }
        await using var tx = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, ct);
        var dl = await db.DeadLetters.FirstOrDefaultAsync(x => x.Id == deadLetterId && x.TenantId == actor.TenantId, ct);
        if (dl is null)
        {
            return new FabricError(404, "dead_letter_not_found", "dead letter not found");
        }
        if (dl.Status != DeadLetterStatus.Open)
        {
            return new FabricError(409, "dead_letter_resolved", $"dead letter is {dl.Status}");
        }
        var run = await db.Runs.FirstAsync(r => r.Id == dl.RunId, ct);
        var now = clock.GetUtcNow();
        dl.Status = retry ? DeadLetterStatus.Retried : DeadLetterStatus.Discarded;
        dl.ResolvedAt = now;
        dl.ResolvedBy = actor.Id;
        run.Status = retry ? RunStatus.Executing : RunStatus.Abandoned;
        run.CompletedAt = retry ? null : now;
        run.UpdatedAt = now;
        await audit.RecordAsync(run.TenantId, run.Id, actor.Id, retry ? "workflow.dead-letter.retried" : "workflow.dead-letter.discarded",
            new { deadLetterId = dl.Id, dl.Attempts }, correlationId, ct);
        await db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);
        await ResumeAsync(run.ElsaInstanceId, dl.BookmarkId, ct);
        return null;
    }

    public async Task<FabricError?> CancelAsync(FabricActor actor, Guid runId, string? reason, string correlationId, CancellationToken ct)
    {
        await using var tx = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, ct);
        var run = await db.Runs.FirstOrDefaultAsync(r => r.Id == runId && r.TenantId == actor.TenantId, ct);
        if (run is null)
        {
            return new FabricError(404, "run_not_found", "run not found");
        }
        if (!actor.Has(FabricRoles.Admin) && !string.Equals(run.InitiatedBy, actor.Id, StringComparison.OrdinalIgnoreCase))
        {
            return new FabricError(403, "forbidden", "only the initiator or a workflow admin may cancel");
        }
        if (run.Status is not (RunStatus.Pending or RunStatus.AwaitingApproval or RunStatus.AwaitingSignature or RunStatus.DeadLettered))
        {
            return new FabricError(409, "run_not_cancellable", $"run is {run.Status}");
        }
        var now = clock.GetUtcNow();
        var openGates = await db.Gates.Where(g => g.RunId == run.Id && g.Status == GateStatus.Open).ToListAsync(ct);
        var openDeadLetters = await db.DeadLetters.Where(x => x.RunId == run.Id && x.Status == DeadLetterStatus.Open).ToListAsync(ct);
        openGates.ForEach(g => { g.Status = GateStatus.Cancelled; g.ClosedAt = now; });
        openDeadLetters.ForEach(x => { x.Status = DeadLetterStatus.Discarded; x.ResolvedAt = now; x.ResolvedBy = actor.Id; });
        run.Status = RunStatus.Cancelled;
        run.CompletedAt = now;
        run.UpdatedAt = now;
        await audit.RecordAsync(run.TenantId, run.Id, actor.Id, "workflow.run.cancelled", new { reason }, correlationId, ct);
        await db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);

        foreach (var bookmarkId in openGates.Select(g => g.BookmarkId).Concat(openDeadLetters.Select(x => x.BookmarkId)))
        {
            await ResumeAsync(run.ElsaInstanceId, bookmarkId, ct);
        }
        return null;
    }

    private async Task ResumeAsync(string? instanceId, string? bookmarkId, CancellationToken ct)
    {
        if (instanceId is null || bookmarkId is null)
        {
            return;
        }
        var result = await resumer.ResumeAsync(new ResumeBookmarkRequest { WorkflowInstanceId = instanceId, BookmarkId = bookmarkId }, ct);
        if (!result.Matched)
        {
            log.LogWarning("Bookmark {BookmarkId} on instance {InstanceId} was not matched", bookmarkId, instanceId);
        }
    }

    public static JsonObject ParseParameters(WorkflowRun run) =>
        JsonNode.Parse(run.ParametersJson) as JsonObject ?? throw new JsonException("run parameters are not an object");
}
