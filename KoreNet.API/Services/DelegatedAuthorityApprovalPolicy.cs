namespace KoreNet.API.Services;

/// <summary>
/// Human approval bands from DA-HVP-001-PROD. The maker is the authenticated
/// originator, so RequiredApprovalCount is the number of additional human votes.
/// This policy is independent of agent/runbook execution controls.
/// </summary>
public static class DelegatedAuthorityApprovalPolicy
{
    public const string CheckerRole = "CHECKER";
    public const string Releaser1Role = "RELEASER-1";
    public const string Releaser2Role = "RELEASER-2";
    public const string ComplianceRole = "COMPLIANCE";
    public const string CfoRole = "CFO";

    private static readonly IReadOnlyDictionary<string, string[]> RoleAliases =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            [CheckerRole] = [CheckerRole, "APPROVER_TREASURY", "release.conditional"],
            [Releaser1Role] = [Releaser1Role, "release.conditional"],
            [Releaser2Role] = [Releaser2Role, "release.execute"],
            [ComplianceRole] = [ComplianceRole, "APPROVER_COMPLIANCE", "compliance.execute", "ComplianceOfficer"],
            [CfoRole] = [CfoRole]
        };

    public static DelegatedAuthorityApprovalBand Resolve(decimal amountZar)
    {
        if (amountZar <= 0)
            throw new ArgumentOutOfRangeException(nameof(amountZar), "Approval value must be positive.");

        return amountZar switch
        {
            <= 1_000_000m => new("B1", 1, [CheckerRole], false),
            <= 10_000_000m => new("B2", 2, [CheckerRole, Releaser1Role], false),
            <= 25_000_000m => new("B3", 2, [CheckerRole, Releaser2Role], false),
            <= 50_000_000m => new("B3-X", 3, [CheckerRole, Releaser2Role, ComplianceRole], true),
            _ => new("B4", 4, [CheckerRole, Releaser2Role, ComplianceRole, CfoRole], true)
        };
    }

    public static string? MatchRequiredRole(
        IEnumerable<string> requiredRoles,
        IEnumerable<string> actorRoles,
        IEnumerable<string>? occupiedRoles = null)
    {
        var actorSet = new HashSet<string>(actorRoles, StringComparer.OrdinalIgnoreCase);
        var occupiedSet = new HashSet<string>(
            occupiedRoles ?? Array.Empty<string>(),
            StringComparer.OrdinalIgnoreCase);

        return requiredRoles.FirstOrDefault(requiredRole =>
            !occupiedSet.Contains(requiredRole) &&
            RoleAliases.TryGetValue(requiredRole, out var aliases) &&
            aliases.Any(actorSet.Contains));
    }

    public static void EnsureMakerCheckerSeparation(string makerId, string actorId)
    {
        if (string.Equals(makerId, actorId, StringComparison.OrdinalIgnoreCase))
            throw new UnauthorizedAccessException("The maker cannot approve or reject their own request");
    }
}

public sealed record DelegatedAuthorityApprovalBand(
    string BandId,
    int RequiredApprovalCount,
    string[] RequiredApproverRoles,
    bool ComplianceSignOffRequired);