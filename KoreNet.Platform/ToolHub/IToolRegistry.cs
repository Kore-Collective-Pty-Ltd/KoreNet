using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.ToolHub;

/// <summary>
/// Health status reported for a tool by the health monitor.
/// </summary>
public enum ToolHealth
{
    Unknown,
    Healthy,
    Degraded,
    Unhealthy,
}

/// <summary>Point-in-time health snapshot for a tool.</summary>
public sealed record ToolHealthStatus(string Tool, ToolHealth Health, string? Detail, DateTimeOffset ObservedUtc);

/// <summary>
/// The Tool Hub — the single source of truth for every capability on the platform.
/// Supports dynamic registration, discovery, version management, health, feature flags,
/// tenant/agent assignment, and hot-swap (enable/disable/upgrade/rollback/promote) with
/// zero downtime. No tool registry is ever hardcoded.
/// </summary>
public interface IToolRegistry
{
    /// <summary>Registers or upgrades a tool version and makes it the active version. Idempotent per (tool, version).</summary>
    Task<ToolDescriptor> RegisterAsync(ToolDescriptor descriptor, CorrelationContext context, CancellationToken cancellationToken = default);

    /// <summary>Removes a tool and all its versions.</summary>
    Task<bool> RemoveAsync(string tool, CorrelationContext context, CancellationToken cancellationToken = default);

    /// <summary>Enables the active version of a tool.</summary>
    Task<ToolDescriptor?> EnableAsync(string tool, CorrelationContext context, CancellationToken cancellationToken = default);

    /// <summary>Disables the active version of a tool (withdrawn from discovery/execution, kept registered).</summary>
    Task<ToolDescriptor?> DisableAsync(string tool, CorrelationContext context, CancellationToken cancellationToken = default);

    /// <summary>Rolls the active version back to the previously active version.</summary>
    Task<ToolDescriptor?> RollbackAsync(string tool, CorrelationContext context, CancellationToken cancellationToken = default);

    /// <summary>Promotes a specific version onto a release channel (e.g. Preview → Stable).</summary>
    Task<ToolDescriptor?> PromoteAsync(string tool, string version, ReleaseChannel channel, CorrelationContext context, CancellationToken cancellationToken = default);

    /// <summary>Toggles a tool's feature flag on/off.</summary>
    Task<ToolDescriptor?> SetFeatureFlagAsync(string tool, bool enabled, CorrelationContext context, CancellationToken cancellationToken = default);

    /// <summary>Gets the active descriptor for a tool.</summary>
    ToolDescriptor? Get(string tool);

    /// <summary>Gets a specific registered version of a tool.</summary>
    ToolDescriptor? GetVersion(string tool, string version);

    /// <summary>Lists all registered versions of a tool (newest first).</summary>
    IReadOnlyList<ToolDescriptor> GetVersions(string tool);

    /// <summary>Discovers active tools matching the query.</summary>
    IReadOnlyList<ToolDescriptor> Discover(ToolQuery query);

    /// <summary>Lists all distinct categories currently in use.</summary>
    IReadOnlyList<string> Categories();

    /// <summary>Records a reported health status for a tool.</summary>
    void ReportHealth(ToolHealthStatus status);

    /// <summary>Gets the latest reported health for a tool.</summary>
    ToolHealthStatus GetHealth(string tool);
}
