namespace KoreNet.Platform.Contracts;

/// <summary>
/// Registration record for an agent (AI or automation) participating in the platform.
/// Agents discover capabilities through the Tool Hub and never hold hardcoded tool URLs.
/// </summary>
public sealed class AgentDescriptor
{
    public required string AgentId { get; init; }

    public required string DisplayName { get; init; }

    public string Description { get; init; } = string.Empty;

    /// <summary>Tenant the agent operates within (null = platform-wide).</summary>
    public string? TenantId { get; init; }

    /// <summary>Categories the agent is allowed to discover.</summary>
    public IReadOnlyList<string> AllowedCategories { get; init; } = Array.Empty<string>();

    /// <summary>Permissions granted to the agent for governance evaluation.</summary>
    public IReadOnlySet<string> Permissions { get; init; } =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase);

    public DateTimeOffset RegisteredUtc { get; init; } = DateTimeOffset.UtcNow;

    /// <summary>Projects this agent into a <see cref="PlatformPrincipal"/> for governance calls.</summary>
    public PlatformPrincipal ToPrincipal() => new()
    {
        Id = AgentId,
        AgentId = AgentId,
        IsAgent = true,
        TenantId = TenantId,
        Permissions = Permissions,
    };
}
