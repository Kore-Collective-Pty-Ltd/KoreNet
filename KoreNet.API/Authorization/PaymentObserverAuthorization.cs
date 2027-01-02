using System.Security.Claims;

namespace KoreNet.API.Authorization;

public static class PaymentObserverAuthorization
{
    public const string Scheme = "EntraPaymentObserver";

    public static ClaimsPrincipal? MapPrincipal(ClaimsPrincipal? principal, string? configuredClient, string tenant)
    {
        if (!Guid.TryParse(configuredClient, out var client) || client == Guid.Empty ||
            !Guid.TryParse(tenant, out var tenantId) || tenantId == Guid.Empty ||
            principal?.Identities.ToArray() is not { Length: 1 } identities)
            return null;
        var identity = identities[0];
        if (!identity.IsAuthenticated || identity.AuthenticationType != Scheme)
            return null;
        string? Unique(string type)
        {
            var values = identity.FindAll(type).Select(c => c.Value).ToArray();
            return values.Length == 1 ? values[0] : null;
        }
        if (!Guid.TryParse(Unique("tid"), out var claimTenant) || claimTenant != tenantId ||
            !Guid.TryParse(Unique("azp"), out var caller) || caller != client ||
            !Guid.TryParse(Unique("oid"), out var user) || user == Guid.Empty ||
            Unique("scp") != "transfers.read")
            return null;
        var tokenTypes = identity.FindAll("idtyp").ToArray();
        if (tokenTypes.Length > 1 || tokenTypes.Any(c => c.Value != "user"))
            return null;
        return new ClaimsPrincipal(new ClaimsIdentity(new[]
        {
            new Claim(ClaimTypes.NameIdentifier, user.ToString()),
            new Claim("tenant", tenantId.ToString()),
            new Claim("permission", "transfers.read"),
            new Claim("tid", tenantId.ToString()),
            new Claim("oid", user.ToString()),
            new Claim("azp", client.ToString()),
            new Claim("scp", "transfers.read")
        }, Scheme));
    }
}
