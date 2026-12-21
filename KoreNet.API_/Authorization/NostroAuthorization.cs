using System.Security.Claims;

namespace KoreNet.API.Authorization;

public static class NostroAuthorization
{
    public const string AccessPolicy = "NostroAccess";
    public const string ManagePolicy = "NostroManage";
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

    public static bool HasManageScope(ClaimsPrincipal user)
    {
        return user.FindAll("scp")
            .SelectMany(claim => claim.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries))
            .Contains(ManageScope, StringComparer.Ordinal);
    }
}