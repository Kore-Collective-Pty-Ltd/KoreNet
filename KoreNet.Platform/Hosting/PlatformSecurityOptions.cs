namespace KoreNet.Platform.Hosting;

/// <summary>
/// Configures how an authenticated caller's claims are projected onto the platform
/// <see cref="Contracts.PlatformPrincipal"/> for RBAC (roles/permissions) and ABAC
/// (attribute) governance. Bind from configuration; nothing about identity mapping is
/// hardcoded, so a host targets Entra ID, a custom IdP, or gateway-injected claims
/// without changing platform code.
/// </summary>
public sealed class PlatformSecurityOptions
{
    /// <summary>Claim types carrying RBAC roles.</summary>
    public IList<string> RoleClaimTypes { get; } = new List<string>
    {
        System.Security.Claims.ClaimTypes.Role,
        "roles",
        "role",
    };

    /// <summary>Claim types carrying fine-grained permissions.</summary>
    public IList<string> PermissionClaimTypes { get; } = new List<string> { "permissions", "permission" };

    /// <summary>Claim types whose space-delimited values are expanded into permissions (e.g. OAuth <c>scope</c>).</summary>
    public IList<string> ScopeClaimTypes { get; } = new List<string> { "scope", "scp" };

    /// <summary>Claim types mapped verbatim into the ABAC attribute bag (key = claim type).</summary>
    public IList<string> AbacClaimTypes { get; } = new List<string>();

    /// <summary>
    /// Claims whose type starts with this prefix are added to the ABAC attribute bag with the
    /// prefix stripped from the key (e.g. <c>attr_region=eu</c> → <c>region=eu</c>). Empty disables.
    /// </summary>
    public string AttributeClaimPrefix { get; set; } = "attr_";

    /// <summary>Claim types (in order) used to resolve the caller's stable id.</summary>
    public IList<string> SubjectClaimTypes { get; } = new List<string>
    {
        "oid",
        System.Security.Claims.ClaimTypes.NameIdentifier,
        "sub",
    };

    /// <summary>Claim types (in order) used to resolve the caller's tenant.</summary>
    public IList<string> TenantClaimTypes { get; } = new List<string> { "tid", "tenant" };

    /// <summary>Claim type identifying an autonomous agent caller (its value becomes the agent id).</summary>
    public string AgentClaimType { get; set; } = "agent_id";
}
