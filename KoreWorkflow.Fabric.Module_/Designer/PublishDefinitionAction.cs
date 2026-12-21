using System.Text.Json.Nodes;
using KoreWorkflow.Fabric.Actions;
using KoreWorkflow.Fabric.Data;
using KoreWorkflow.Fabric.Services;
using Microsoft.EntityFrameworkCore;

namespace KoreWorkflow.Fabric.Designer;

/// <summary>
/// Publishes one immutable designer definition version. It only runs as a governed run, so a different
/// workflow.approver must approve it first; the version digest is pinned in the run parameters, and the
/// definition is re-validated against the live registry before it is marked Published.
/// </summary>
public sealed class PublishDefinitionAction : IFabricAction
{
    public const string ActionKey = "workflow.definition.publish";

    public FabricActionDescriptor Descriptor { get; } = new()
    {
        Key = ActionKey,
        DisplayName = "Publish workflow definition",
        Description = "Marks a designer definition version as Published after one independent approval. The previously published version is superseded.",
        Category = "designer",
        RequiredApprovals = 1,
        MaxAttempts = 1,
        Parameters =
        [
            new FabricParameter("definitionId", "string", true, "Designer definition id", 36),
            new FabricParameter("version", "number", true, "Definition version to publish"),
            new FabricParameter("definitionDigest", "string", true, "SHA-256 digest of the version being approved", 64),
        ],
    };

    public async Task<FabricActionResult> ExecuteAsync(FabricActionContext context, CancellationToken cancellationToken)
    {
        if (!Guid.TryParse(context.GetString("definitionId"), out var definitionId))
        {
            return FabricActionResult.Permanent("definitionId must be a GUID");
        }
        if (context.Parameters["version"] is not JsonValue v || !v.TryGetValue<int>(out var version) || version < 1)
        {
            return FabricActionResult.Permanent("version must be a positive integer");
        }
        var digest = context.GetString("definitionDigest");

        var db = context.Services.GetRequiredService<FabricDbContext>();
        var registry = context.Services.GetRequiredService<FabricActionRegistry>();
        var audit = context.Services.GetRequiredService<AuditLog>();
        var clock = context.Services.GetRequiredService<TimeProvider>();

        await using var tx = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, cancellationToken);
        var definition = await db.Definitions.FirstOrDefaultAsync(d => d.Id == definitionId && d.TenantId == context.TenantId, cancellationToken);
        var target = definition is null ? null : await db.DefinitionVersions
            .FirstOrDefaultAsync(x => x.DefinitionId == definitionId && x.Version == version, cancellationToken);
        if (definition is null || target is null)
        {
            return FabricActionResult.Permanent("definition version not found");
        }
        if (target.Digest != digest)
        {
            return FabricActionResult.Permanent("definition digest does not match the approved version");
        }
        if (target.Status == DefinitionVersionStatus.Published)
        {
            return target.PublishRunId == context.RunId
                ? FabricActionResult.Success(Output(definitionId, version, digest))
                : FabricActionResult.Permanent($"version {version} is already published");
        }
        if (target.Status != DefinitionVersionStatus.Draft)
        {
            return FabricActionResult.Permanent($"version {version} is {target.Status} and cannot be published");
        }

        var enabled = (await db.Actions.AsNoTracking().Where(a => a.Enabled).Select(a => a.Key).ToListAsync(cancellationToken)).ToHashSet(StringComparer.Ordinal);
        var check = DefinitionValidator.Validate(JsonNode.Parse(target.DefinitionJson), registry, enabled);
        if (!check.Valid || check.Digest != target.Digest)
        {
            return FabricActionResult.Permanent("definition no longer validates against the registry: " + string.Join("; ", check.Errors));
        }

        var now = clock.GetUtcNow();
        var previous = await db.DefinitionVersions
            .Where(x => x.DefinitionId == definitionId && x.Status == DefinitionVersionStatus.Published).ToListAsync(cancellationToken);
        previous.ForEach(p => p.Status = DefinitionVersionStatus.Superseded);
        target.Status = DefinitionVersionStatus.Published;
        target.PublishRunId = context.RunId;
        target.PublishedAt = now;
        definition.PublishedVersion = version;
        definition.UpdatedAt = now;
        await audit.RecordAsync(context.TenantId, context.RunId, context.InitiatedBy, "workflow.definition.published",
            new { definitionId, definition.Name, version, digest, superseded = previous.Select(p => p.Version) }, context.CorrelationId, cancellationToken);
        await db.SaveChangesAsync(cancellationToken);
        await tx.CommitAsync(cancellationToken);
        return FabricActionResult.Success(Output(definitionId, version, digest));
    }

    private static JsonObject Output(Guid id, int version, string digest) => new()
    {
        ["definitionId"] = id.ToString("D"),
        ["version"] = version,
        ["definitionDigest"] = digest,
    };
}
