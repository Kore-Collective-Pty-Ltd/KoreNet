using System.Security.Claims;
using Fabric.Data.Data;
using KoreNet.Common.Krpt;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Messaging;

public sealed record KrptConfigRollbackResource(
    string OrganizationId, string ActorId, string EntityId, string ConfigType, int TargetVersion);

public sealed class KrptConfigRollbackRequirement : IAuthorizationRequirement
{
    public string Operation => "RollbackConfigAsync";
}

public sealed class KrptConfigRollbackHostAdapter(
    KrptTriggerRegistry registry,
    IKrptConfigRollbackHistorySource source,
    IKrptConfigRollbackAuditSink audit,
    ILogger<KrptConfigRollbackAdapter> logger,
    TimeProvider clock)
{
    public const string Source = "KoreNet.API.EntityGovernanceService";

    public Task<KrptConfigRollbackDeclaration> InspectAsync(
        HttpContext context, KrptConfigRollbackRequest request, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(context);
        ArgumentNullException.ThrowIfNull(request);
        var identity = KrptConfigRollbackHistorySource.Identity(context.User);
        var spec = registry.Get(KrptConfigRollbackAdapter.Id);
        var eventId = Guid.NewGuid().ToString("D");
        var envelope = new KrptEnvelope
        {
            TriggerId = spec.Id, Domain = spec.Domain, Kind = spec.Kind, Risk = spec.Risk,
            Authorization = spec.Authorization, Boundary = spec.Boundary, ExecutionMode = spec.Mode,
            Version = registry.SchemaVersion, AuditClassification = spec.AuditClassification,
            DataClassification = spec.DataClassification, KrptId = eventId,
            CorrelationId = context.TraceIdentifier, CausationId = context.TraceIdentifier,
            SourceSystem = Source, SourceEventId = eventId, OrganizationId = identity.OrganizationId,
            ActorId = identity.ActorId, EntityId = request.EntityId, EntityType = "entity-config-version",
            IdempotencyKey = eventId, EvidenceReferences = [$"entity-config-history:{eventId}"],
            CreatedAt = clock.GetUtcNow(), Severity = KrptSeverity.High,
        };
        return new KrptConfigRollbackAdapter(registry, source, audit, logger,
            TimeSpan.FromMinutes(2), TimeSpan.FromSeconds(5), clock).DeclareAsync(envelope, request, ct);
    }
}

public sealed class KrptConfigRollbackHistorySource(
    FabricDbContext database,
    IHttpContextAccessor httpContextAccessor,
    IAuthorizationService authorization,
    TimeProvider clock) : IKrptConfigRollbackHistorySource
{
    public async Task<KrptConfigRollbackHistory?> ReadAuthorizedAsync(
        KrptEnvelope context, KrptConfigRollbackRequest request, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        var http = httpContextAccessor.HttpContext ?? throw new UnauthorizedAccessException("Authenticated host context is required.");
        var principal = new ClaimsPrincipal(http.User.Identities
            .Where(identity => identity.IsAuthenticated).Select(identity => new ClaimsIdentity(identity)));
        var identity = Identity(principal);
        if (context.OrganizationId != identity.OrganizationId || context.ActorId != identity.ActorId ||
            context.CorrelationId != http.TraceIdentifier || context.CausationId != http.TraceIdentifier ||
            context.SourceSystem != KrptConfigRollbackHostAdapter.Source || context.EntityId != request.EntityId ||
            context.TriggerId != KrptConfigRollbackAdapter.Id || context.ExecutionMode != KrptExecutionMode.Observe)
            throw new UnauthorizedAccessException("Rollback history context is not bound to this authenticated request.");

        var resource = new KrptConfigRollbackResource(identity.OrganizationId, identity.ActorId,
            request.EntityId, request.ConfigType, request.TargetVersion);
        var zeroTrust = await authorization.AuthorizeAsync(principal, resource, "ZeroTrust").WaitAsync(ct);
        if (!zeroTrust.Succeeded)
            throw new UnauthorizedAccessException("Rollback history requires ZeroTrust authorization.");
        var access = await authorization.AuthorizeAsync(principal, resource,
            new IAuthorizationRequirement[] { new KrptConfigRollbackRequirement() }).WaitAsync(ct);
        if (!access.Succeeded)
            throw new UnauthorizedAccessException("Rollback history requires tenant/entity operator authorization.");
        ct.ThrowIfCancellationRequested();

        var versions = database.EntityConfigVersions.AsNoTracking()
            .Where(version => version.EntityId == request.EntityId && version.ConfigType == request.ConfigType);
        var rows = await versions.Where(version =>
                database.Entities.Any(entity => entity.EntityId == request.EntityId) &&
                (version.Version == request.TargetVersion || version.Version == versions.Max(candidate => candidate.Version)))
            .OrderByDescending(version => version.Version)
            .Select(version => new { version.Version, version.ConfigData, version.CreatedAt })
            .Take(3).ToListAsync(ct);
        if (rows.Count == 0) return null;
        if (rows.Count > 2 || rows.Select(version => version.Version).Distinct().Count() != rows.Count ||
            rows.Any(version => version.CreatedAt.Kind != DateTimeKind.Utc))
            throw new InvalidOperationException("Rollback version history is ambiguous or lacks UTC timestamps.");
        var current = rows[0];
        var target = rows.SingleOrDefault(version => version.Version == request.TargetVersion);
        return new KrptConfigRollbackHistory(identity.OrganizationId, request.EntityId, request.ConfigType,
            identity.ActorId, context.SourceSystem!, context.SourceEventId!, context.CorrelationId,
            context.EvidenceReferences.Single(), clock.GetUtcNow(),
            new(current.Version, current.ConfigData, new DateTimeOffset(current.CreatedAt)),
            target is null ? null : new(target.Version, target.ConfigData, new DateTimeOffset(target.CreatedAt)));
    }

    internal static (string OrganizationId, string ActorId) Identity(ClaimsPrincipal principal)
    {
        var identities = principal.Identities.Where(identity => identity.IsAuthenticated).ToArray();
        var tenants = identities.SelectMany(identity => identity.FindAll("tenant")).Select(claim => claim.Value).ToArray();
        var actors = identities.SelectMany(identity => identity.FindAll(ClaimTypes.NameIdentifier)).Select(claim => claim.Value).ToArray();
        if (tenants.Length != 1 || actors.Length != 1 || !Bounded(tenants[0]) || !Bounded(actors[0]))
            throw new UnauthorizedAccessException("Exactly one authenticated tenant and operator identity is required.");
        return (tenants[0], actors[0]);
    }

    private static bool Bounded(string value) => !string.IsNullOrWhiteSpace(value) && value.Length <= 256 &&
        !value.Any(char.IsControl);
}