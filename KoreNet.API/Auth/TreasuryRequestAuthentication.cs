using System.Collections.Generic;
using System.Security.Claims;

namespace KoreNet.API.Auth
{
    /// <summary>
    /// Builds the principal granted to a request whose LICK signature verified.
    /// </summary>
    public static class TreasuryRequestAuthentication
    {
        /// <summary>
        /// Only reachable after ValidateLickSignatureAsync / ValidateUniversalLickSignatureAsync
        /// returns true. A failed signature has no identity to construct, so there is
        /// deliberately no counterpart for it.
        /// </summary>
        public static ClaimsIdentity CreateVerifiedLickIdentity(string signerId)
        {
            var claims = new List<Claim>
            {
                new Claim(ClaimTypes.NameIdentifier, signerId),
                new Claim(ClaimTypes.Name, signerId),
                new Claim(ClaimTypes.Role, "SuperAdmin"),
                new Claim("roles", "korevault.write,bitcoin.write,wallet.pair,transfers.write,transfers.read")
            };

            return new ClaimsIdentity(claims, "LICK");
        }
    }
}
