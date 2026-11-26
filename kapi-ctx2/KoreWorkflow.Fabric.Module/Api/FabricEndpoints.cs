using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Data;
using KoreWorkflow.Fabric.Security;
using KoreWorkflow.Fabric.Services;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Api;

public sealed record CancelRequest(string? Reason);

public sealed record EnableRequest(bool Enabled);

public sealed record RegisterSignerKeyRequest(string PublicKeySpki);

public static class FabricEndpoints
{
    public static void MapFabricApi(this WebApplication app)
    {
        var api = app.MapGroup("/api/v1/workflow").RequireAuthorization();

        api.MapGet("/me", (HttpContext http) =>
        {
            var a = FabricActor.From(http.User);
            return Results.Ok(new { a.Id, a.Name, a.TenantId, roles = a.Roles.Order() });
        });

        api.MapGet("/summary", async (HttpContext http, FabricDbContext db, FabricReadiness readiness, CancellationToken ct) =>
        {
            var (ready, dependencies) = await readiness.CheckAsync(db, ct);
            if (!ready)
            {
                return Results.Json(new { status = "not-ready", dependencies }, statusCode: StatusCodes.Status503ServiceUnavailable);
            }
            var tenant = FabricActor.From(http.User).TenantId;
            var byStatus = await db.Runs.AsNoTracking().Where(r => r.TenantId == tenant)
                .GroupBy(r => r.Status).Select(g => new { status = g.Key, count = g.Count() }).ToListAsync(ct);
            return Results.Ok(new
            {
                dependencies,
                runs = byStatus.ToDictionary(x => x.status.ToString(), x => x.count),
                openGates = await db.Gates.CountAsync(g => g.TenantId == tenant && g.Status == GateStatus.Open, ct),
                openDeadLetters = await db.DeadLetters.CountAsync(d => d.TenantId == tenant && d.Status == DeadLetterStatus.Open, ct),
                undispatchedEvents = await db.Outbox.CountAsync(o => o.DispatchedAt == null, ct),
            });
        });

        api.MapGet("/actions", async (FabricDbContext db, FabricActionRegistry registry, CancellationToken ct) =>
        {
            var rows = await db.Actions.AsNoTracking().OrderBy(a => a.Key).ToListAsync(ct);
            return Results.Ok(rows.Select(r => new
            {
                r.Key, r.Version, r.DisplayName, r.Category, r.Enabled, r.UpdatedAt, r.UpdatedBy,
                registered = registry.Find(r.Key) is not null,
                descriptor = registry.Find(r.Key)?.Descriptor,
            }));
        });

        api.MapPost("/actions/{key}/enabled", async (string key, EnableRequest body, HttpContext http, FabricDbContext db, AuditLog audit, TimeProvider clock, CancellationToken ct) =>
        {
            var actor = FabricActor.From(http.User);
            if (!actor.Has(FabricRoles.Admin))
            {
                return Problem(new FabricError(403, "forbidden", $"role '{FabricRoles.Admin}' required"));
            }
            await using var tx = await db.Database.BeginTransactionAsync(ct);
            var row = await db.Actions.FirstOrDefaultAsync(a => a.Key == key, ct);
            if (row is null)
            {
                return Problem(new FabricError(404, "action_not_found", "action not found"));
            }
            row.Enabled = body.Enabled;
            row.UpdatedAt = clock.GetUtcNow();
            row.UpdatedBy = actor.Id;
            await audit.RecordAsync(actor.TenantId, null, actor.Id, body.Enabled ? "workflow.action.enabled" : "workflow.action.disabled",
                new { key }, Correlation.Of(http), ct);
            await db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);
            return Results.Ok(new { row.Key, row.Enabled });
        });

        api.MapPost("/runs", async (StartRunRequest body, HttpContext http, RunService runs, CancellationToken ct) =>
        {
            var key = http.Request.Headers[Correlation.IdempotencyHeader].ToString();
            if (!Correlation.Valid(key))
            {
                return Problem(new FabricError(400, "idempotency_key_required", $"{Correlation.IdempotencyHeader} header (8-128 chars) is required"));
            }
            var (run, replayed, error) = await runs.StartAsync(FabricActor.From(http.User), body, key, Correlation.Of(http), ct);
            if (error is not null)
            {
                return Problem(error);
            }
            http.Response.Headers["Idempotent-Replayed"] = replayed ? "true" : "false";
            return replayed ? Results.Ok(RunView(run!)) : Results.Created($"/api/v1/workflow/runs/{run!.Id}", RunView(run));
        });

        api.MapGet("/runs", async (HttpContext http, FabricDbContext db, string? status, int? take, CancellationToken ct) =>
        {
            var tenant = FabricActor.From(http.User).TenantId;
            var q = db.Runs.AsNoTracking().Where(r => r.TenantId == tenant);
            if (!string.IsNullOrEmpty(status))
            {
                if (!Enum.TryParse<RunStatus>(status, true, out var s))
                {
                    return Problem(new FabricError(400, "invalid_status", "unknown status filter"));
                }
                q = q.Where(r => r.Status == s);
            }
            var rows = await q.OrderByDescending(r => r.CreatedAt).Take(Math.Clamp(take ?? 50, 1, 200)).ToListAsync(ct);
            return Results.Ok(rows.Select(RunView));
        });

        api.MapGet("/runs/{id:guid}", async (Guid id, HttpContext http, FabricDbContext db, CancellationToken ct) =>
        {
            var tenant = FabricActor.From(http.User).TenantId;
            var run = await db.Runs.AsNoTracking().FirstOrDefaultAsync(r => r.Id == id && r.TenantId == tenant, ct);
            if (run is null)
            {
                return Problem(new FabricError(404, "run_not_found", "run not found"));
            }
            var gates = await db.Gates.AsNoTracking().Where(g => g.RunId == id).OrderBy(g => g.CreatedAt).ToListAsync(ct);
            var gateIds = gates.Select(g => g.Id).ToList();
            var decisions = await db.GateDecisions.AsNoTracking().Where(d => gateIds.Contains(d.GateId)).OrderBy(d => d.DecidedAt).ToListAsync(ct);
            return Results.Ok(new
            {
                run = RunView(run),
                parameters = RunService.ParseParameters(run),
                gates = gates.Select(g => new
                {
                    g.Id, kind = g.Kind.ToString(), status = g.Status.ToString(), g.RequiredCount, g.RequiredRole, g.PayloadDigest, g.CreatedAt, g.ClosedAt,
                    decisions = decisions.Where(d => d.GateId == g.Id).Select(d => new { d.Actor, d.Approved, d.Comment, d.SignerKeyId, d.DecidedAt }),
                }),
                attempts = await db.Attempts.AsNoTracking().Where(a => a.RunId == id).OrderBy(a => a.AttemptNumber).ToListAsync(ct),
                deadLetters = await db.DeadLetters.AsNoTracking().Where(d => d.RunId == id).OrderBy(d => d.CreatedAt)
                    .Select(d => new { d.Id, status = d.Status.ToString(), d.Error, d.Attempts, d.CreatedAt, d.ResolvedAt, d.ResolvedBy }).ToListAsync(ct),
                audit = await db.Audit.AsNoTracking().Where(a => a.RunId == id).OrderBy(a => a.Sequence)
                    .Select(a => new { a.Sequence, a.EventType, a.Actor, a.OccurredAt, a.DetailJson, a.Hash }).ToListAsync(ct),
            });
        });

        api.MapPost("/runs/{id:guid}/cancel", async (Guid id, CancelRequest body, HttpContext http, RunService runs, CancellationToken ct) =>
            Done(await runs.CancelAsync(FabricActor.From(http.User), id, body.Reason, Correlation.Of(http), ct)));

        api.MapGet("/gates", async (HttpContext http, FabricDbContext db, CancellationToken ct) =>
        {
            var tenant = FabricActor.From(http.User).TenantId;
            var rows = await (from g in db.Gates.AsNoTracking()
                              join r in db.Runs.AsNoTracking() on g.RunId equals r.Id
                              where g.TenantId == tenant && g.Status == GateStatus.Open
                              orderby g.CreatedAt
                              select new
                              {
                                  g.Id, g.RunId, kind = g.Kind.ToString(), g.RequiredCount, g.RequiredRole, g.PayloadDigest, g.CreatedAt,
                                  r.ActionKey, r.InitiatedBy, r.Reason,
                                  approvals = db.GateDecisions.Count(d => d.GateId == g.Id && d.Approved),
                              }).ToListAsync(ct);
            // Built client-side: SQL Server renders GUIDs upper-case, which would not match the verifier's string.
            return Results.Ok(rows.Select(x => new
            {
                x.Id, x.RunId, x.kind, x.RequiredCount, x.RequiredRole, x.PayloadDigest, x.CreatedAt,
                x.ActionKey, x.InitiatedBy, x.Reason, x.approvals,
                signingString = SignatureVerifier.SigningString(x.Id, x.PayloadDigest),
            }));
        });

        api.MapPost("/gates/{id:guid}/decision", async (Guid id, DecisionRequest body, HttpContext http, RunService runs, CancellationToken ct) =>
            Done(await runs.DecideAsync(FabricActor.From(http.User), id, body, Correlation.Of(http), ct)));

        api.MapGet("/dead-letters", async (HttpContext http, FabricDbContext db, string? status, CancellationToken ct) =>
        {
            var tenant = FabricActor.From(http.User).TenantId;
            var s = Enum.TryParse<DeadLetterStatus>(status, true, out var parsed) ? parsed : DeadLetterStatus.Open;
            var rows = await db.DeadLetters.AsNoTracking().Where(d => d.TenantId == tenant && d.Status == s)
                .OrderByDescending(d => d.CreatedAt).Take(200)
                .Select(d => new { d.Id, d.RunId, d.ActionKey, status = d.Status.ToString(), d.Error, d.Attempts, d.CreatedAt, d.ResolvedAt, d.ResolvedBy })
                .ToListAsync(ct);
            return Results.Ok(rows);
        });

        api.MapPost("/dead-letters/{id:guid}/retry", async (Guid id, HttpContext http, RunService runs, CancellationToken ct) =>
            Done(await runs.ResolveDeadLetterAsync(FabricActor.From(http.User), id, retry: true, Correlation.Of(http), ct)));

        api.MapPost("/dead-letters/{id:guid}/discard", async (Guid id, HttpContext http, RunService runs, CancellationToken ct) =>
            Done(await runs.ResolveDeadLetterAsync(FabricActor.From(http.User), id, retry: false, Correlation.Of(http), ct)));

        api.MapGet("/signer-keys", async (HttpContext http, FabricDbContext db, CancellationToken ct) =>
        {
            var tenant = FabricActor.From(http.User).TenantId;
            return Results.Ok(await db.SignerKeys.AsNoTracking().Where(k => k.TenantId == tenant).OrderBy(k => k.Owner)
                .Select(k => new { k.Id, k.Owner, k.Active, k.ActivatedBy, k.RegisteredAt, k.ActivatedAt, k.RevokedAt }).ToListAsync(ct));
        });

        api.MapPost("/signer-keys", async (RegisterSignerKeyRequest body, HttpContext http, FabricDbContext db, AuditLog audit, TimeProvider clock, CancellationToken ct) =>
        {
            var actor = FabricActor.From(http.User);
            if (!actor.Has(FabricRoles.Signer))
            {
                return Problem(new FabricError(403, "forbidden", $"role '{FabricRoles.Signer}' required"));
            }
            if (!SignatureVerifier.TryImport(body.PublicKeySpki, out var err))
            {
                return Problem(new FabricError(400, "invalid_public_key", err));
            }
            var id = SignatureVerifier.KeyId(body.PublicKeySpki);
            await using var tx = await db.Database.BeginTransactionAsync(ct);
            if (await db.SignerKeys.AnyAsync(k => k.Id == id, ct))
            {
                return Problem(new FabricError(409, "key_exists", "public key already registered"));
            }
            db.SignerKeys.Add(new SignerKey
            {
                Id = id, Owner = actor.Id, TenantId = actor.TenantId, PublicKeySpki = body.PublicKeySpki, Active = false, RegisteredAt = clock.GetUtcNow(),
            });
            await audit.RecordAsync(actor.TenantId, null, actor.Id, "workflow.signer-key.registered", new { keyId = id }, Correlation.Of(http), ct);
            await db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);
            return Results.Created($"/api/v1/workflow/signer-keys/{id}", new { id, active = false });
        });

        api.MapPost("/signer-keys/{id}/activate", (string id, HttpContext http, FabricDbContext db, AuditLog audit, TimeProvider clock, CancellationToken ct) =>
            SetKeyStateAsync(id, activate: true, http, db, audit, clock, ct));

        api.MapPost("/signer-keys/{id}/revoke", (string id, HttpContext http, FabricDbContext db, AuditLog audit, TimeProvider clock, CancellationToken ct) =>
            SetKeyStateAsync(id, activate: false, http, db, audit, clock, ct));

        api.MapGet("/audit", async (HttpContext http, FabricDbContext db, long? before, int? take, CancellationToken ct) =>
        {
            var tenant = FabricActor.From(http.User).TenantId;
            var q = db.Audit.AsNoTracking().Where(a => a.TenantId == tenant);
            if (before is not null)
            {
                q = q.Where(a => a.Sequence < before);
            }
            return Results.Ok(await q.OrderByDescending(a => a.Sequence).Take(Math.Clamp(take ?? 100, 1, 500))
                .Select(a => new { a.Sequence, a.RunId, a.EventType, a.Actor, a.CorrelationId, a.OccurredAt, a.DetailJson, a.Hash }).ToListAsync(ct));
        });

        api.MapGet("/audit/verify", async (HttpContext http, AuditLog audit, CancellationToken ct) =>
        {
            if (!FabricActor.From(http.User).Has(FabricRoles.Admin))
            {
                return Problem(new FabricError(403, "forbidden", $"role '{FabricRoles.Admin}' required"));
            }
            var (valid, count, brokenAt) = await audit.VerifyChainAsync(ct);
            return Results.Ok(new { valid, entriesChecked = count, brokenAtSequence = brokenAt });
        });
    }

    private static async Task<IResult> SetKeyStateAsync(string id, bool activate, HttpContext http, FabricDbContext db, AuditLog audit, TimeProvider clock, CancellationToken ct)
    {
        var actor = FabricActor.From(http.User);
        if (!actor.Has(FabricRoles.Admin))
        {
            return Problem(new FabricError(403, "forbidden", $"role '{FabricRoles.Admin}' required"));
        }
        await using var tx = await db.Database.BeginTransactionAsync(ct);
        var key = await db.SignerKeys.FirstOrDefaultAsync(k => k.Id == id && k.TenantId == actor.TenantId, ct);
        if (key is null)
        {
            return Problem(new FabricError(404, "key_not_found", "signer key not found"));
        }
        if (activate && key.Owner == actor.Id)
        {
            return Problem(new FabricError(403, "separation_of_duties", "a signer key must be activated by a different admin"));
        }
        if (key.RevokedAt is not null)
        {
            return Problem(new FabricError(409, "key_revoked", "revoked keys cannot change state"));
        }
        var now = clock.GetUtcNow();
        key.Active = activate;
        if (activate)
        {
            key.ActivatedAt = now;
            key.ActivatedBy = actor.Id;
        }
        else
        {
            key.RevokedAt = now;
        }
        await audit.RecordAsync(actor.TenantId, null, actor.Id, activate ? "workflow.signer-key.activated" : "workflow.signer-key.revoked",
            new { keyId = id, owner = key.Owner }, Correlation.Of(http), ct);
        await db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);
        return Results.Ok(new { key.Id, key.Active, key.RevokedAt });
    }

    private static object RunView(WorkflowRun r) => new
    {
        r.Id, r.ActionKey, r.ActionVersion, status = r.Status.ToString(), r.CorrelationId, r.IdempotencyKey, r.InitiatedBy,
        r.Reason, r.ParametersDigest, r.ElsaInstanceId, r.AttemptCount, r.LastError, r.ResultJson, r.CreatedAt, r.UpdatedAt, r.CompletedAt,
    };

    private static IResult Done(FabricError? error) => error is null ? Results.Ok(new { ok = true }) : Problem(error);

    private static IResult Problem(FabricError e) => Results.Json(new { error = e.Code, detail = e.Detail }, statusCode: e.Status);
}
