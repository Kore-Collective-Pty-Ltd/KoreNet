using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.ToolHub;

public sealed record KrptFeatureEnabledEvidence
{
    public required ToolUpdated SourceEvent { get; init; }
    public required string FeatureFlag { get; init; }
    public required ToolLifecycle Lifecycle { get; init; }
    public required bool Servable { get; init; }
    public required DateTimeOffset InspectedAt { get; init; }

    public static KrptFeatureEnabledEvidence Inspect(
        ToolUpdated sourceEvent,
        IToolRegistry registry,
        CorrelationContext context,
        DateTimeOffset inspectedAt,
        TimeSpan maximumEventAge,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(sourceEvent);
        ArgumentNullException.ThrowIfNull(registry);
        ArgumentNullException.ThrowIfNull(context);
        cancellationToken.ThrowIfCancellationRequested();
        if (maximumEventAge <= TimeSpan.Zero)
            throw new ArgumentOutOfRangeException(nameof(maximumEventAge));
        if (sourceEvent.TimestampUtc == default || sourceEvent.TimestampUtc > inspectedAt ||
            inspectedAt - sourceEvent.TimestampUtc > maximumEventAge)
            throw new ArgumentException("The source event timestamp is missing, future, or stale.", nameof(sourceEvent));

        if (!string.Equals(sourceEvent.Change, "feature-on", StringComparison.Ordinal))
            throw new ArgumentException("The source event is not a feature-on update.", nameof(sourceEvent));
        if (string.IsNullOrWhiteSpace(context.TenantId) ||
            !string.Equals(context.TenantId, context.Principal.TenantId, StringComparison.Ordinal) ||
            !string.Equals(sourceEvent.TenantId, context.TenantId, StringComparison.Ordinal))
            throw new ArgumentException("Feature evidence requires a matching explicit tenant context.", nameof(context));
        if (string.IsNullOrWhiteSpace(context.CorrelationId) ||
            !string.Equals(sourceEvent.CorrelationId, context.CorrelationId, StringComparison.Ordinal) ||
            !string.Equals(sourceEvent.CausationId, context.CausationId, StringComparison.Ordinal))
            throw new ArgumentException("Feature evidence must preserve the source correlation and causation.", nameof(context));
        if (string.IsNullOrWhiteSpace(sourceEvent.Tool) || string.IsNullOrWhiteSpace(sourceEvent.Version))
            throw new ArgumentException("Feature evidence requires a tool and version.", nameof(sourceEvent));

        var descriptor = registry.Get(sourceEvent.Tool)
            ?? throw new InvalidOperationException("The source tool is no longer registered.");
        if (!string.Equals(descriptor.Version, sourceEvent.Version, StringComparison.Ordinal))
            throw new InvalidOperationException("The source event does not describe the active tool version.");
        if (string.IsNullOrWhiteSpace(descriptor.FeatureFlag) || !descriptor.FeatureEnabled)
            throw new InvalidOperationException("The registered tool has no enabled feature flag.");
        if (descriptor.Tenants.Count > 0 && !descriptor.Tenants.Any(tenant =>
            string.Equals(tenant, context.TenantId, StringComparison.Ordinal)))
            throw new InvalidOperationException("The registered tool is outside the evidence tenant scope.");
        if (descriptor.UpdatedUtc > sourceEvent.TimestampUtc)
            throw new InvalidOperationException("The registered tool state supersedes the source event.");

        return new KrptFeatureEnabledEvidence
        {
            SourceEvent = sourceEvent,
            FeatureFlag = descriptor.FeatureFlag,
            Lifecycle = descriptor.Lifecycle,
            Servable = descriptor.IsServable(context.TenantId, context.Principal.AgentId),
            InspectedAt = inspectedAt,
        };
    }
}