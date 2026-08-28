using System.Security.Claims;

namespace KoreNet.API.Authorization;

public static class NostroAuthorization
{
    public const string ManagePolicy = "NostroManage";
    public const string ManageScope = "Nostro.Manage";

    public static bool HasManageScope(ClaimsPrincipal user)
    {
        return user.FindAll("scp")
            .SelectMany(claim => claim.Value.Split(' ', StringSplitOptions.RemoveEmptyEntries))
            .Contains(ManageScope, StringComparer.Ordinal);
    }
}