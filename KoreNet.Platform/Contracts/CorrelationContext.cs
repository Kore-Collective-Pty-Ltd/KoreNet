namespace KoreNet.Platform.Contracts;

/// <summary>
/// Identity of the caller (human user, service, or AI agent) invoking a platform
/// capability. Carries the RBAC roles / granted permissions and the ABAC attribute
/// bag that the governance engine evaluates. Never contains secrets.
/// </summary>
public sealed class PlatformPrincipal
{
    /// <summary>Stable identifier of the caller (user OID, service principal id, or agent id).</summary>
    public string Id { get; init; } = "anonymous";

    /// <summary>Tenant the caller is acting within. <c>null</c> means the platform (root) tenant.</summary>
    public string? TenantId { get; init; }

    /// <summary>RBAC roles granted to the caller.</summary>
    public IReadOnlySet<string> Roles { get; init; } = EmptySet;

    /// <summary>Fine-grained permissions granted to the caller (used for tool permission checks).</summary>
    public IReadOnlySet<string> Permissions { get; init; } = EmptySet;

    /// <summary>ABAC attribute bag (e.g. clearance level, region, department).</summary>
    public IReadOnlyDictionary<string, string> Attributes { get; init; } =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

    /// <summary><c>true</c> when the caller is an autonomous agent rather than a human.</summary>
    public bool IsAgent { get; init; }

    /// <summary>Agent identifier when <see cref="IsAgent"/> is <c>true</c>.</summary>
    public string? AgentId { get; init; }

    internal static readonly IReadOnlySet<string> EmptySet =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase);

    /// <summary>The anonymous, no-permission principal used when no identity is present.</summary>
    public static PlatformPrincipal Anonymous { get; } = new();
}

/// <summary>
/// Ambient execution context threaded through every request, event, log entry, MCP call,
/// and tool execution. Enforces the platform correlation standard (correlationId +
/// causationId) and carries the acting principal and tenant.
/// </summary>
public sealed class CorrelationContext
{
    /// <summary>End-to-end trace identifier for the logical operation.</summary>
    public string CorrelationId { get; init; } = Guid.NewGuid().ToString("D");

    /// <summary>Identifier of the message/action that directly caused this one.</summary>
    public string? CausationId { get; init; }

    /// <summary>Tenant scope for the operation (defaults to the principal's tenant).</summary>
    public string? TenantId { get; init; }

    /// <summary>The acting principal.</summary>
    public PlatformPrincipal Principal { get; init; } = PlatformPrincipal.Anonymous;

    /// <summary>Creates a fresh context, generating a correlation id when none is supplied.</summary>
    public static CorrelationContext Create(
        string? correlationId = null,
        string? causationId = null,
        PlatformPrincipal? principal = null)
    {
        var p = principal ?? PlatformPrincipal.Anonymous;
        return new CorrelationContext
        {
            CorrelationId = string.IsNullOrWhiteSpace(correlationId)
                ? Guid.NewGuid().ToString("D")
                : correlationId,
            CausationId = causationId,
            TenantId = p.TenantId,
            Principal = p,
        };
    }

    /// <summary>
    /// Derives a child context whose <see cref="CausationId"/> is this context's
    /// <see cref="CorrelationId"/>, preserving the causal chain for downstream steps.
    /// </summary>
    public CorrelationContext Derive() => new()
    {
        CorrelationId = Guid.NewGuid().ToString("D"),
        CausationId = CorrelationId,
        TenantId = TenantId,
        Principal = Principal,
    };
}
