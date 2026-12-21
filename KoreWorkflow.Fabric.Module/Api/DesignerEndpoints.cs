using System.Text.Json.Nodes;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Data;
using KoreWorkflow.Fabric.Designer;
using KoreWorkflow.Fabric.Security;
using KoreWorkflow.Fabric.Services;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Api;

public sealed record ValidateDefinitionRequest(JsonNode? Definition);

public sealed record CreateDefinitionRequest(string? Name, string? Description, JsonNode? Definition, string? ChangeNote);

public sealed record SaveVersionRequest(int ExpectedLatestVersion, JsonNode? Definition, string? ChangeNote);

/// <summary>
/// Workflow designer API: registry-derived templates, validation and versioned draft persistence. Saving a
/// draft has no runtime effect; publishing is only possible through a governed
/// <see cref="PublishDefinitionAction"/> run, which needs an independent approval.
/// </summary>
public static class DesignerEndpoints
{
    public static void MapDesignerApi(this WebApplication app)
    {
        var api = app.MapGroup("/api/v1/workflow/designer").RequireAuthorization();

        api.MapGet("/templates", async (FabricDbContext db, FabricActionRegistry registry, CancellationToken ct) =>
        {
            var rows = await db.Actions.AsNoTracking().ToDictionaryAsync(a => a.Key, ct);
            var publish = registry.Find(PublishDefinitionAction.ActionKey);
            return Results.Ok(new
            {
                templates = registry.All.Select(a => a.Descriptor)
                    .Where(d => !DefinitionValidator.NonComposable.Contains(d.Key) && !d.HasFinancialEffect)
                    .OrderBy(d => d.Category).ThenBy(d => d.Key)
                    .Select(d => new
                    {
                        d.Key, d.Version, d.DisplayName, d.Description, d.Category,
                        d.RequiredApprovals, d.ApproverRole, d.RequiredSignatures, d.SignerRole, d.Parameters,
                        enabled = rows.TryGetValue(d.Key, out var r) && r.Enabled,
                        definition = DefinitionValidator.TemplateFor(d),
                    }),
                publishAction = new
                {
                    key = PublishDefinitionAction.ActionKey,
                    registered = publish is not null,
                    enabled = rows.TryGetValue(PublishDefinitionAction.ActionKey, out var p) && p.Enabled,
                    requiredApprovals = publish?.Descriptor.RequiredApprovals,
                    approverRole = publish?.Descriptor.ApproverRole,
                },
                limits = new { maxSteps = DefinitionValidator.MaxSteps, maxQuorum = DefinitionValidator.MaxQuorum },
            });
        });

        api.MapPost("/validate", async (ValidateDefinitionRequest body, HttpContext http, FabricDbContext db, FabricActionRegistry registry, CancellationToken ct) =>
        {
            if (!FabricActor.From(http.User).Has(FabricRoles.Operator))
            {
                return Problem(403, "forbidden", $"role '{FabricRoles.Operator}' required");
            }
            return Results.Ok(View(DefinitionValidator.Validate(body.Definition, registry, await EnabledKeysAsync(db, ct))));
        });

        api.MapGet("/definitions", async (HttpContext http, FabricDbContext db, CancellationToken ct) =>
        {
            var tenant = FabricActor.From(http.User).TenantId;
            return Results.Ok(await db.Definitions.AsNoTracking().Where(d => d.TenantId == tenant).OrderBy(d => d.Name)
                .Select(d => new { d.Id, d.Name, d.Description, d.LatestVersion, d.PublishedVersion, d.CreatedBy, d.CreatedAt, d.UpdatedAt })
                .ToListAsync(ct));
        });

        api.MapGet("/definitions/{id:guid}", async (Guid id, HttpContext http, FabricDbContext db, CancellationToken ct) =>
        {
            var tenant = FabricActor.From(http.User).TenantId;
            var d = await db.Definitions.AsNoTracking().FirstOrDefaultAsync(x => x.Id == id && x.TenantId == tenant, ct);
            if (d is null)
            {
                return Problem(404, "definition_not_found", "definition not found");
            }
            var versions = await db.DefinitionVersions.AsNoTracking().Where(v => v.DefinitionId == id).OrderByDescending(v => v.Version).ToListAsync(ct);
            var idText = id.ToString("D");
            var publishRuns = (await db.Runs.AsNoTracking()
                    .Where(r => r.TenantId == tenant && r.ActionKey == PublishDefinitionAction.ActionKey && r.ParametersJson.Contains(idText))
                    .OrderByDescending(r => r.CreatedAt).Take(50).ToListAsync(ct))
                .Select(r => (Run: r, Params: RunService.ParseParameters(r)))
                .Where(x => x.Params["definitionId"]?.GetValue<string>() == idText)
                .Select(x => new
                {
                    x.Run.Id, status = x.Run.Status.ToString(), version = x.Params["version"]?.GetValue<int>(), x.Run.InitiatedBy,
                    x.Run.LastError, x.Run.CreatedAt, x.Run.UpdatedAt,
                });
            return Results.Ok(new
            {
                d.Id, d.Name, d.Description, d.LatestVersion, d.PublishedVersion, d.CreatedBy, d.CreatedAt, d.UpdatedAt,
                versions = versions.Select(v => new
                {
                    v.Version, status = v.Status.ToString(), v.Digest, v.ActionKey, v.ChangeNote, v.CreatedBy, v.CreatedAt, v.PublishRunId, v.PublishedAt,
                    definition = JsonNode.Parse(v.DefinitionJson),
                }),
                publishRuns,
            });
        });

        api.MapPost("/definitions", async (CreateDefinitionRequest body, HttpContext http, FabricDbContext db, FabricActionRegistry registry,
            AuditLog audit, TimeProvider clock, CancellationToken ct) =>
        {
            var actor = FabricActor.From(http.User);
            if (!actor.Has(FabricRoles.Operator))
            {
                return Problem(403, "forbidden", $"role '{FabricRoles.Operator}' required");
            }
            if (!DefinitionValidator.IsValidName(body.Name))
            {
                return Problem(400, "invalid_name", "name must be 3-128 characters of letters, digits, space, '.', '_', ':' or '-'");
            }
            if (body.Description?.Length > 1024 || body.ChangeNote?.Length > 1024)
            {
                return Problem(400, "too_long", "description and changeNote are limited to 1024 characters");
            }
            var check = DefinitionValidator.Validate(body.Definition, registry, await EnabledKeysAsync(db, ct));
            if (!check.Valid)
            {
                return Results.Json(new { error = "invalid_definition", detail = string.Join("; ", check.Errors), validation = View(check) }, statusCode: 400);
            }

            await using var tx = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, ct);
            if (await db.Definitions.AnyAsync(x => x.TenantId == actor.TenantId && x.Name == body.Name, ct))
            {
                return Problem(409, "definition_exists", "a definition with this name already exists");
            }
            var now = clock.GetUtcNow();
            var definition = new WorkflowDefinition
            {
                Id = Guid.NewGuid(), TenantId = actor.TenantId, Name = body.Name!, Description = body.Description, LatestVersion = 1,
                CreatedBy = actor.Id, CreatedAt = now, UpdatedAt = now,
            };
            db.Definitions.Add(definition);
            db.DefinitionVersions.Add(NewVersion(definition, 1, check, body.ChangeNote, actor.Id, now));
            await audit.RecordAsync(actor.TenantId, null, actor.Id, "workflow.definition.created",
                new { definitionId = definition.Id, definition.Name, version = 1, digest = check.Digest, check.ActionKey }, Correlation.Of(http), ct);
            await db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);
            return Results.Created($"/api/v1/workflow/designer/definitions/{definition.Id}", new { definition.Id, version = 1, digest = check.Digest });
        });

        api.MapPost("/definitions/{id:guid}/versions", async (Guid id, SaveVersionRequest body, HttpContext http, FabricDbContext db,
            FabricActionRegistry registry, AuditLog audit, TimeProvider clock, CancellationToken ct) =>
        {
            var actor = FabricActor.From(http.User);
            if (!actor.Has(FabricRoles.Operator))
            {
                return Problem(403, "forbidden", $"role '{FabricRoles.Operator}' required");
            }
            if (body.ChangeNote?.Length > 1024)
            {
                return Problem(400, "too_long", "changeNote is limited to 1024 characters");
            }
            var check = DefinitionValidator.Validate(body.Definition, registry, await EnabledKeysAsync(db, ct));
            if (!check.Valid)
            {
                return Results.Json(new { error = "invalid_definition", detail = string.Join("; ", check.Errors), validation = View(check) }, statusCode: 400);
            }

            await using var tx = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, ct);
            var definition = await db.Definitions.FirstOrDefaultAsync(x => x.Id == id && x.TenantId == actor.TenantId, ct);
            if (definition is null)
            {
                return Problem(404, "definition_not_found", "definition not found");
            }
            if (definition.LatestVersion != body.ExpectedLatestVersion)
            {
                return Problem(409, "version_conflict", $"latest version is {definition.LatestVersion}; reload before saving");
            }
            var now = clock.GetUtcNow();
            var version = definition.LatestVersion + 1;
            definition.LatestVersion = version;
            definition.UpdatedAt = now;
            db.DefinitionVersions.Add(NewVersion(definition, version, check, body.ChangeNote, actor.Id, now));
            await audit.RecordAsync(actor.TenantId, null, actor.Id, "workflow.definition.version.saved",
                new { definitionId = id, version, digest = check.Digest, check.ActionKey }, Correlation.Of(http), ct);
            await db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);
            return Results.Created($"/api/v1/workflow/designer/definitions/{id}", new { definition.Id, version, digest = check.Digest });
        });
    }

    private static WorkflowDefinitionVersion NewVersion(WorkflowDefinition d, int version, DefinitionValidation check, string? note, string actor, DateTimeOffset now) => new()
    {
        DefinitionId = d.Id, TenantId = d.TenantId, Version = version, DefinitionJson = check.Normalised!.ToJsonString(), Digest = check.Digest!,
        ActionKey = check.ActionKey!, Status = DefinitionVersionStatus.Draft, ChangeNote = note, CreatedBy = actor, CreatedAt = now,
    };

    private static async Task<IReadOnlySet<string>> EnabledKeysAsync(FabricDbContext db, CancellationToken ct) =>
        (await db.Actions.AsNoTracking().Where(a => a.Enabled).Select(a => a.Key).ToListAsync(ct)).ToHashSet(StringComparer.Ordinal);

    private static object View(DefinitionValidation v) => new
    {
        valid = v.Valid, errors = v.Errors, definition = v.Normalised, digest = v.Digest, actionKey = v.ActionKey, runtimeParameters = v.RuntimeParameters,
    };

    private static IResult Problem(int status, string code, string detail) => Results.Json(new { error = code, detail }, statusCode: status);
}
