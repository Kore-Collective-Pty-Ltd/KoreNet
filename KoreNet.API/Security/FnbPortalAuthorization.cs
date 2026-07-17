using System.Security.Claims;

namespace KoreNet.API.Security;

/// <summary>
/// FNB portal upload authority: superadmin, FNB superadmin, credit authority, or configured operator emails.
/// </summary>
public static class FnbPortalAuthorization
{
    public static readonly string[] PortalUploadRoles =
    [
        "superadmin",
        "SuperAdmin",
        "fnb_superadmin",
        "fnb-superadmin",
        "credit_authority",
        "credit-authority",
    ];

    public static bool HasPortalUploadAuthority(ClaimsPrincipal? user, IConfiguration configuration)
    {
        if (user?.Identity?.IsAuthenticated != true)
        {
            return false;
        }

        foreach (var role in PortalUploadRoles)
        {
            if (user.IsInRole(role))
            {
                return true;
            }
        }

        var rolesClaim = user.FindFirst("roles")?.Value ?? string.Empty;
        foreach (var role in PortalUploadRoles)
        {
            if (rolesClaim.Contains(role, StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }
        }

        var email = ResolveEmail(user);
        if (string.IsNullOrWhiteSpace(email))
        {
            return false;
        }

        var allowed = configuration.GetSection("FnbPortal:SuperAdminEmails").Get<string[]>()
            ?? ["bryan@korenet.cloud"];
        return allowed.Any(a => string.Equals(a.Trim(), email, StringComparison.OrdinalIgnoreCase));
    }

    public static string? ResolveEmail(ClaimsPrincipal user) =>
        user.FindFirst(ClaimTypes.Email)?.Value
        ?? user.FindFirst("email")?.Value
        ?? user.FindFirst("preferred_username")?.Value;
}
