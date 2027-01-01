using System.Security.Claims;
using KoreNet.API.Authorization;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class PaymentObserverAuthorizationTests
{
    private const string Tenant = "c44685be-fd01-4433-a3b6-c46d3e11b82c";
    private const string Client = "903b637d-c599-42d0-9ab5-cfed6bdafd44";
    private const string UserId = "12345678-0000-4000-a000-000000000001";

    private static ClaimsPrincipal Principal(params Claim[] extra) => new(new ClaimsIdentity(
        new[] { new Claim("tid", Tenant), new Claim("oid", UserId), new Claim("azp", Client),
            new Claim("scp", "transfers.read") }.Concat(extra), PaymentObserverAuthorization.Scheme));

    [Fact]
    public void MapsOnlyReadPermissionAndBoundUserWithoutImportingRoles()
    {
        var result = PaymentObserverAuthorization.MapPrincipal(
            Principal(new Claim("permission", "transfers.write"), new Claim("roles", "superadmin")), Client, Tenant);
        Assert.NotNull(result);
        Assert.Equal(UserId, result.FindFirst(ClaimTypes.NameIdentifier)?.Value);
        Assert.Equal(Tenant, result.FindFirst("tenant")?.Value);
        Assert.Equal("transfers.read", Assert.Single(result.FindAll("permission")).Value);
        Assert.Empty(result.FindAll("roles"));
    }

    [Theory]
    [InlineData("tid", "12345678-0000-4000-a000-000000000002")]
    [InlineData("oid", "00000000-0000-0000-0000-000000000000")]
    [InlineData("oid", "operator")]
    [InlineData("azp", "12345678-0000-4000-a000-000000000002")]
    [InlineData("scp", "transfers.write")]
    [InlineData("scp", "transfers.read transfers.write")]
    public void RejectsUnboundOrOverbroadDelegation(string type, string value)
    {
        var claims = Principal().Claims.Where(c => c.Type != type).Append(new Claim(type, value));
        var principal = new ClaimsPrincipal(new ClaimsIdentity(claims, PaymentObserverAuthorization.Scheme));
        Assert.Null(PaymentObserverAuthorization.MapPrincipal(principal, Client, Tenant));
    }

    [Theory]
    [InlineData("tid")]
    [InlineData("oid")]
    [InlineData("azp")]
    [InlineData("scp")]
    public void RejectsMissingOrDuplicateBindingClaims(string type)
    {
        var source = Principal();
        var missing = new ClaimsPrincipal(new ClaimsIdentity(source.Claims.Where(c => c.Type != type), PaymentObserverAuthorization.Scheme));
        Assert.Null(PaymentObserverAuthorization.MapPrincipal(missing, Client, Tenant));
        var duplicate = Principal(new Claim(type, source.FindFirst(type)!.Value));
        Assert.Null(PaymentObserverAuthorization.MapPrincipal(duplicate, Client, Tenant));
    }

    [Fact]
    public void RejectsAppOnlyUnauthenticatedForeignSchemeAndMixedIdentities()
    {
        Assert.Null(PaymentObserverAuthorization.MapPrincipal(Principal(new Claim("idtyp", "app")), Client, Tenant));
        Assert.Null(PaymentObserverAuthorization.MapPrincipal(new ClaimsPrincipal(new ClaimsIdentity(Principal().Claims)), Client, Tenant));
        Assert.Null(PaymentObserverAuthorization.MapPrincipal(new ClaimsPrincipal(new ClaimsIdentity(Principal().Claims, "Bearer")), Client, Tenant));
        var mixed = Principal();
        mixed.AddIdentity(new ClaimsIdentity(new[] { new Claim("permission", "transfers.read") }, "Bearer"));
        Assert.Null(PaymentObserverAuthorization.MapPrincipal(mixed, Client, Tenant));
        Assert.Null(PaymentObserverAuthorization.MapPrincipal(Principal(), null, Tenant));
    }
}
