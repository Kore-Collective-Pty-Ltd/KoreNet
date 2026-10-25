using System.Linq;
using System.Security.Claims;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authentication;

namespace KoreNet.API.Auth
{
    /// <summary>
    /// Expands comma-joined <c>roles</c> claims on session tokens (e.g. M365 login,
    /// which carries <c>roles</c> but no <c>permission</c> claims) into individual
    /// <c>permission</c> claims so the TransfersWrite/KoreVaultWrite/etc. policies can
    /// authorize them. Entries are copied verbatim — role names that are not permission
    /// names simply match no policy. Idempotent: existing claims are never duplicated.
    /// </summary>
    public sealed class RolesToPermissionsClaimsTransformation : IClaimsTransformation
    {
        public Task<ClaimsPrincipal> TransformAsync(ClaimsPrincipal principal)
        {
            if (principal.Identity is not ClaimsIdentity identity)
            {
                return Task.FromResult(principal);
            }

            foreach (var rolesClaim in identity.FindAll("roles").ToList())
            {
                foreach (var entry in rolesClaim.Value.Split(','))
                {
                    var permission = entry.Trim();
                    if (permission.Length > 0 && !identity.HasClaim("permission", permission))
                    {
                        identity.AddClaim(new Claim("permission", permission));
                    }
                }
            }

            return Task.FromResult(principal);
        }
    }
}
