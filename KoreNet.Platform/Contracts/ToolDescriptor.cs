namespace KoreNet.Platform.Contracts;

/// <summary>
/// Minimal, allocation-light semantic version supporting the platform's versioning
/// requirement (stable/latest/preview/deprecated release channels layer on top).
/// </summary>
public readonly record struct SemanticVersion(int Major, int Minor, int Patch, string? PreRelease)
    : IComparable<SemanticVersion>
{
    /// <summary>Attempts to parse <paramref name="value"/> as <c>major.minor.patch[-prerelease]</c>.</summary>
    public static bool TryParse(string? value, out SemanticVersion version)
    {
        version = default;
        if (string.IsNullOrWhiteSpace(value)) return false;

        var core = value;
        string? pre = null;
        var dash = value.IndexOf('-');
        if (dash >= 0)
        {
            core = value[..dash];
            pre = value[(dash + 1)..];
            if (pre.Length == 0) return false;
        }

        var parts = core.Split('.');
        if (parts.Length != 3) return false;
        if (!int.TryParse(parts[0], out var major) || major < 0) return false;
        if (!int.TryParse(parts[1], out var minor) || minor < 0) return false;
        if (!int.TryParse(parts[2], out var patch) || patch < 0) return false;

        version = new SemanticVersion(major, minor, patch, pre);
        return true;
    }

    /// <summary>Parses a semantic version or throws <see cref="FormatException"/>.</summary>
    public static SemanticVersion Parse(string value) =>
        TryParse(value, out var v) ? v : throw new FormatException($"Invalid semantic version: '{value}'.");

    /// <inheritdoc />
    public int CompareTo(SemanticVersion other)
    {
        var c = Major.CompareTo(other.Major);
        if (c != 0) return c;
        c = Minor.CompareTo(other.Minor);
        if (c != 0) return c;
        c = Patch.CompareTo(other.Patch);
        if (c != 0) return c;

        // A version with a pre-release tag is lower precedence than the same core release.
        return (PreRelease, other.PreRelease) switch
        {
            (null, null) => 0,
            (null, not null) => 1,
            (not null, null) => -1,
            var (a, b) => string.CompareOrdinal(a, b),
        };
    }

    /// <inheritdoc />
    public override string ToString() =>
        PreRelease is null ? $"{Major}.{Minor}.{Patch}" : $"{Major}.{Minor}.{Patch}-{PreRelease}";

    public static bool operator <(SemanticVersion a, SemanticVersion b) => a.CompareTo(b) < 0;
    public static bool operator >(SemanticVersion a, SemanticVersion b) => a.CompareTo(b) > 0;
    public static bool operator <=(SemanticVersion a, SemanticVersion b) => a.CompareTo(b) <= 0;
    public static bool operator >=(SemanticVersion a, SemanticVersion b) => a.CompareTo(b) >= 0;
}

/// <summary>Lifecycle state of a registered tool version.</summary>
public enum ToolLifecycle
{
    /// <summary>Registered but not yet servable.</summary>
    Draft,
    /// <summary>Live and discoverable/executable.</summary>
    Enabled,
    /// <summary>Registered but temporarily withdrawn from discovery/execution.</summary>
    Disabled,
    /// <summary>Superseded; still resolvable but flagged for retirement.</summary>
    Deprecated,
}

/// <summary>Release channel a tool version is published on.</summary>
public enum ReleaseChannel
{
    Stable,
    Latest,
    Preview,
    Deprecated,
}

/// <summary>Deployment/roll-out strategy for hot-swapping tool versions.</summary>
public enum DeploymentStrategy
{
    Standard,
    Canary,
    BlueGreen,
}

/// <summary>
/// A governed, versioned, tenant/agent-scoped registration of a <see cref="ToolMetadata"/>
/// inside the Tool Hub. This is the unit the platform discovers, governs, audits,
/// orchestrates, and projects into the MCP catalog.
/// </summary>
public sealed class ToolDescriptor
{
    public required ToolMetadata Metadata { get; init; }

    public ToolLifecycle Lifecycle { get; init; } = ToolLifecycle.Enabled;

    public ReleaseChannel Channel { get; init; } = ReleaseChannel.Stable;

    /// <summary>Tenants allowed to see/use this tool. Empty = all tenants.</summary>
    public IReadOnlySet<string> Tenants { get; init; } =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase);

    /// <summary>Agents allowed to see/use this tool. Empty = all agents.</summary>
    public IReadOnlySet<string> Agents { get; init; } =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase);

    /// <summary>Optional feature-flag name gating this tool.</summary>
    public string? FeatureFlag { get; init; }

    /// <summary>Whether the gating feature flag is currently on (ignored when <see cref="FeatureFlag"/> is null).</summary>
    public bool FeatureEnabled { get; init; } = true;

    public DeploymentStrategy DeploymentStrategy { get; init; } = DeploymentStrategy.Standard;

    /// <summary>Traffic percentage (0-100) for canary deployments.</summary>
    public int CanaryPercent { get; init; } = 100;

    public DateTimeOffset RegisteredUtc { get; init; } = DateTimeOffset.UtcNow;

    public DateTimeOffset UpdatedUtc { get; init; } = DateTimeOffset.UtcNow;

    /// <summary>Convenience accessor for the tool id.</summary>
    public string Tool => Metadata.Tool;

    /// <summary>Convenience accessor for the version string.</summary>
    public string Version => Metadata.Version;

    /// <summary>True when the tool is servable to the given tenant/agent right now.</summary>
    public bool IsServable(string? tenantId, string? agentId)
    {
        if (Lifecycle == ToolLifecycle.Disabled || Lifecycle == ToolLifecycle.Draft) return false;
        if (FeatureFlag is not null && !FeatureEnabled) return false;
        if (Tenants.Count > 0 && (tenantId is null || !Tenants.Contains(tenantId))) return false;
        if (Agents.Count > 0 && agentId is not null && !Agents.Contains(agentId)) return false;
        return true;
    }

    /// <summary>Produces a copy with an updated lifecycle and refreshed <see cref="UpdatedUtc"/>.</summary>
    public ToolDescriptor With(
        ToolLifecycle? lifecycle = null,
        ReleaseChannel? channel = null,
        bool? featureEnabled = null) => new()
        {
            Metadata = Metadata,
            Lifecycle = lifecycle ?? Lifecycle,
            Channel = channel ?? Channel,
            Tenants = Tenants,
            Agents = Agents,
            FeatureFlag = FeatureFlag,
            FeatureEnabled = featureEnabled ?? FeatureEnabled,
            DeploymentStrategy = DeploymentStrategy,
            CanaryPercent = CanaryPercent,
            RegisteredUtc = RegisteredUtc,
            UpdatedUtc = DateTimeOffset.UtcNow,
        };
}

/// <summary>Discovery filter applied to Tool Hub / MCP catalog reads.</summary>
public sealed class ToolQuery
{
    public string? TenantId { get; init; }
    public string? AgentId { get; init; }
    public string? Category { get; init; }
    public ReleaseChannel? Channel { get; init; }
    public bool McpOnly { get; init; }
    public bool OrchestratableOnly { get; init; }
    public bool IncludeDisabled { get; init; }

    /// <summary>Determines whether the descriptor passes this filter.</summary>
    public bool Matches(ToolDescriptor d)
    {
        if (!IncludeDisabled && !d.IsServable(TenantId, AgentId)) return false;
        if (Category is not null && !string.Equals(d.Metadata.Category, Category, StringComparison.OrdinalIgnoreCase)) return false;
        if (Channel is not null && d.Channel != Channel) return false;
        if (McpOnly && !d.Metadata.McpEnabled) return false;
        if (OrchestratableOnly && !d.Metadata.Orchestratable) return false;
        return true;
    }
}
