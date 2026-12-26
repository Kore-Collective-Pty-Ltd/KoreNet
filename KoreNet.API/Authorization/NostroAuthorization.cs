using System.Security.Claims;

namespace KoreNet.API.Authorization;

public static class NostroAuthorization
{
    public const string AccessPolicy = "NostroAccess";
    public const string ManagePolicy = "NostroManage";
    public const string EscrowReadPolicy = "EscrowRead";
    public const string AuditorReadRole = "Auditor.Read";
    public const string ManageScope = "Nostro.Manage";
    public const string EntraScheme = "EntraNostro";
    public const string DefaultTenantId = "c44685be-fd01-4433-a3b6-c46d3e11b82c";
    public const string DefaultApiAudience = "f6a77858-9d43-4d13-9978-722eefd7558f";

    public static string[] ParseAudiences(string? configuredAudiences)
    {
        var audiences = (configuredAudiences ?? DefaultApiAudience)
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);

        return audiences.Length == 0 ? [DefaultApiAudience] : audiences;
    }

    public static bool HasEscrowReadAccess(ClaimsPrincipal? user, string? configuredAuditorClientIds)
    {
        var identities = user?.Identities.Where(identity => identity.IsAuthenticated).ToArray();
        if (identities is null || identities.Length == 0)
            return false;

        if (identities.Any(identity => !IsAppOnlyMachineIdentity(identity)))
            return true;

        var allowedClientIds = (configuredAuditorClientIds ?? string.Empty)
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        if (allowedClientIds.Length == 0)
            return false;

        return identities.Any(identity =>
            IsAppOnlyMachineIdentity(identity) &&
            HasRole(identity, AuditorReadRole) &&
            ClientId(identity) is string clientId &&
            allowedClientIds.Contains(clientId, StringComparer.OrdinalIgnoreCase));
    }

    private static bool IsAppOnlyMachineIdentity(ClaimsIdentity identity)
    {
        if (identity.Claims.Any(claim => claim.Type == "idtyp" && claim.Value == "app"))
            return true;
        var hasClientCredentialIdentity = identity.Claims.Any(claim => claim.Type is "appid" or "azp");
        var hasDelegatedScopes = identity.Claims.Any(claim => claim.Type == "scp");
        return hasClientCredentialIdentity && !hasDelegatedScopes;
    }

    private static bool HasRole(ClaimsIdentity identity, string role) =>
        identity.Claims.Any(claim =>
            (claim.Type == "roles" || claim.Type == ClaimTypes.Role) &&
            string.Equals(claim.Value, role, StringComparison.Ordinal));

    private static string? ClientId(ClaimsIdentity identity) =>
        identity.Claims.FirstOrDefault(claim => claim.Type == "appid")?.Value ??
        identity.Claims.FirstOrDefault(claim => claim.Type == "azp")?.Value;

    public static bool HasManageScope(ClaimsPrincipal user)
    {
        return user.FindAll("scp")
            .SelectMany(claim => claim.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries))
            .Contains(ManageScope, StringComparer.Ordinal);
    }
}