using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;

namespace KoreNet.API.Auth;

/// <summary>
/// Expands <c>roles</c> claims (comma-joined string, repeated claims, or values
/// already split by the token validator) into individual <c>permission</c> claims.
///
/// Session JWTs minted by AuthController — including the M365 auth-code flow —
/// carry authorizations in a single comma-joined <c>roles</c> claim, while
/// policies such as <c>TransfersWrite</c> require <c>permission</c> claims.
/// This transformation bridges the two for every authentication scheme.
/// Idempotent: values already present as <c>permission</c> claims are skipped.
/// </summary>
public class RolesToPermissionsClaimsTransformation : IClaimsTransformation
{
    public Task<ClaimsPrincipal> TransformAsync(ClaimsPrincipal principal)
    {
        if (principal.Identity is not ClaimsIdentity identity || !identity.IsAuthenticated)
            return Task.FromResult(principal);

        var existing = new HashSet<string>(
            identity.FindAll("permission").Select(c => c.Value),
            StringComparer.Ordinal);

        foreach (var roleClaim in identity.FindAll("roles").ToList())
        {
            foreach (var value in roleClaim.Value.Split(',', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries))
            {
                if (existing.Add(value))
                    identity.AddClaim(new Claim("permission", value));
            }
        }

        return Task.FromResult(principal);
    }
}
