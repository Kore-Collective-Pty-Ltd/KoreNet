using System.Diagnostics;
using System.Security.Claims;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;
using KoreNet.Platform.Hosting;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.Platform.ToolHub;

public sealed record KrptFeatureEnabledEvent : PlatformEvent
{
    public override string EventType => "KRPT.FEATURE.ENABLED";
    public required string EventId { get; init; }
    public required string ActorId { get; init; }
    public required string Tool { get; init; }
    public required string Version { get; init; }
    public required string FeatureFlag { get; init; }
    public required ToolLifecycle Lifecycle { get; init; }
    public required bool Servable { get; init; }
    public string? TraceId { get; init; }
}

public sealed class KrptFeatureEnabledControl
{
    private readonly IToolRegistry _registry;
    private readonly IEventPublisher _events;
    private readonly IAuthorizationService _authorization;
    private readonly AuthorizationPolicy _operatorPolicy;
    private readonly PlatformSecurityOptions _security;

    public KrptFeatureEnabledControl(IToolRegistry registry, IEventPublisher events,
        IAuthorizationService authorization, AuthorizationPolicy operatorPolicy,
        PlatformSecurityOptions security)
    {
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(events);
        ArgumentNullException.ThrowIfNull(authorization);
        ArgumentNullException.ThrowIfNull(operatorPolicy);
        ArgumentNullException.ThrowIfNull(security);
        _registry = registry;
        _events = events;
        _authorization = authorization;
        _operatorPolicy = operatorPolicy;
        _security = security;
    }

    public async Task<KrptFeatureEnabledEvent?> EnableAsync(string tool, ClaimsPrincipal caller,
        CorrelationContext context, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(tool);
        ArgumentNullException.ThrowIfNull(caller);
        ArgumentNullException.ThrowIfNull(context);
        cancellationToken.ThrowIfCancellationRequested();
        var identities = caller.Identities.Where(identity => identity.IsAuthenticated).ToArray();
        var claims = identities.SelectMany(identity => identity.Claims).ToArray();
        var tenants = claims.Where(claim => _security.TenantClaimTypes.Contains(claim.Type))
            .Select(claim => claim.Value).Distinct(StringComparer.Ordinal).ToArray();
        var actor = _security.SubjectClaimTypes.Select(type =>
            claims.FirstOrDefault(claim => claim.Type == type)?.Value)
            .FirstOrDefault(value => !string.IsNullOrWhiteSpace(value));
        if (identities.Length != 1 || actor is null || tenants.Length != 1 ||
            string.IsNullOrWhiteSpace(tenants[0]) ||
            claims.Any(claim => claim.Type == _security.AgentClaimType) ||
            context.Principal.IsAgent || context.Principal.AgentId is not null ||
            !string.Equals(actor, context.Principal.Id, StringComparison.Ordinal) ||
            !string.Equals(tenants[0], context.TenantId, StringComparison.Ordinal) ||
            !string.Equals(tenants[0], context.Principal.TenantId, StringComparison.Ordinal))
            throw new UnauthorizedAccessException("Feature enablement requires a tenant-bound authenticated operator.");
        if (string.IsNullOrWhiteSpace(context.CorrelationId))
            throw new ArgumentException("Feature enablement requires correlation metadata.", nameof(context));

        var descriptor = _registry.Get(tool);
        if (descriptor is null) return null;
        if (string.IsNullOrWhiteSpace(descriptor.FeatureFlag))
            throw new InvalidOperationException("Only a registered feature flag can be enabled.");
        if (descriptor.Tenants.Count > 0 && !descriptor.Tenants.Any(tenant =>
                string.Equals(tenant, tenants[0], StringComparison.Ordinal)))
            throw new UnauthorizedAccessException("The feature is outside the operator tenant scope.");

        var authorized = await _authorization.AuthorizeAsync(caller, descriptor, _operatorPolicy);
        cancellationToken.ThrowIfCancellationRequested();
        if (!authorized.Succeeded)
            throw new UnauthorizedAccessException("The host operator policy denied feature enablement.");

        var current = _registry.Get(tool);
        if (!ReferenceEquals(descriptor, current))
            throw new InvalidOperationException("Tool state changed during authorization; reevaluation is required.");
        if (descriptor.FeatureEnabled) return null;

        var eventId = Guid.NewGuid().ToString("D");
        var enabled = await _registry.SetFeatureFlagAsync(tool, true, context, cancellationToken);
        if (enabled is null || !enabled.FeatureEnabled ||
            !string.Equals(enabled.Version, descriptor.Version, StringComparison.Ordinal) ||
            !string.Equals(enabled.FeatureFlag, descriptor.FeatureFlag, StringComparison.Ordinal))
            throw new InvalidOperationException("The requested feature state was not confirmed by the registry.");
        var observation = new KrptFeatureEnabledEvent
        {
            EventId = eventId,
            CorrelationId = context.CorrelationId,
            CausationId = context.CausationId,
            TenantId = tenants[0],
            ActorId = actor,
            TimestampUtc = enabled.UpdatedUtc,
            Tool = enabled.Tool,
            Version = enabled.Version,
            FeatureFlag = enabled.FeatureFlag!,
            Lifecycle = enabled.Lifecycle,
            Servable = enabled.IsServable(tenants[0], null),
            TraceId = Activity.Current?.TraceId.ToString(),
        };
        await _events.PublishAsync(observation, cancellationToken);
        return observation;
    }
}