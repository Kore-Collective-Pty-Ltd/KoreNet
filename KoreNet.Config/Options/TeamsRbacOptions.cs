namespace KoreNet.Config.Options;

/// <summary>
/// RBAC configuration options for Teams integration
/// </summary>
public class TeamsRbacOptions
{
    public const string SectionName = "Teams:Rbac";

    /// <summary>
    /// Azure AD group to role mappings
    /// </summary>
    public Dictionary<string, string> GroupRoleMappings { get; set; } = new()
    {
        { "Treasury Exec Approvers", "APPROVER_TREASURY" },
        { "Compliance Exec Approvers", "APPROVER_COMPLIANCE" },
        { "KoreNet Ops Operators", "OPERATOR" },
        { "Sentinel Users", "SENTINEL_EXECUTOR" },
        { "KoreNet Admins", "ADMIN" }
    };

    /// <summary>
    /// Action to required roles mappings
    /// </summary>
    public Dictionary<string, string[]> ActionRoleMappings { get; set; } = new()
    {
        { "trace", new[] { "OPERATOR", "ADMIN" } },
        { "escalate", new[] { "OPERATOR", "ADMIN" } },
        { "approve", new[] { "APPROVER_TREASURY", "APPROVER_COMPLIANCE", "ADMIN" } },
        { "reject", new[] { "APPROVER_TREASURY", "APPROVER_COMPLIANCE", "ADMIN" } },
        { "execute", new[] { "SENTINEL_EXECUTOR", "ADMIN" } },
        { "release", new[] { "OPERATOR", "ADMIN" } },
        { "view_case", new[] { "OPERATOR", "APPROVER_TREASURY", "APPROVER_COMPLIANCE", "SENTINEL_EXECUTOR", "VIEWER", "ADMIN" } },
        { "view_pack", new[] { "OPERATOR", "APPROVER_TREASURY", "APPROVER_COMPLIANCE", "SENTINEL_EXECUTOR", "VIEWER", "ADMIN" } }
    };

    /// <summary>
    /// Whether to enforce strict RBAC (deny if no matching role)
    /// </summary>
    public bool EnforceStrict { get; set; } = true;

    /// <summary>
    /// Whether to allow admin override for all actions
    /// </summary>
    public bool AllowAdminOverride { get; set; } = true;

    /// <summary>
    /// Cache duration for group memberships in minutes
    /// </summary>
    public int GroupCacheMinutes { get; set; } = 15;

    /// <summary>
    /// Whether to log RBAC evaluations
    /// </summary>
    public bool LogEvaluations { get; set; } = true;

    /// <summary>
    /// Azure AD group names for Treasury approvers
    /// </summary>
    public string[] TreasuryApproverGroups { get; set; } = { "Treasury Exec Approvers" };

    /// <summary>
    /// Azure AD group names for Compliance approvers
    /// </summary>
    public string[] ComplianceApproverGroups { get; set; } = { "Compliance Exec Approvers" };

    /// <summary>
    /// Azure AD group names for Operators
    /// </summary>
    public string[] OperatorGroups { get; set; } = { "KoreNet Ops Operators" };

    /// <summary>
    /// Azure AD group names for Sentinel executors
    /// </summary>
    public string[] SentinelExecutorGroups { get; set; } = { "Sentinel Users" };

    /// <summary>
    /// Azure AD group names for Admins
    /// </summary>
    public string[] AdminGroups { get; set; } = { "KoreNet Admins" };
}
