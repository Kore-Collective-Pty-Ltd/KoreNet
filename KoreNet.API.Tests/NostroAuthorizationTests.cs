using System.Security.Claims;
using KoreNet.API.Authorization;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class NostroAuthorizationTests
{
    [Theory]
    [InlineData(false, null, null, false)]
    [InlineData(true, null, null, false)]
    [InlineData(true, null, "Nostro.Manage", false)]
    [InlineData(true, "Nostro.Manage", null, true)]
    [InlineData(true, "openid Nostro.Manage profile", null, true)]
    [InlineData(true, "Nostro.Manage.All", null, false)]
    public async Task NostroManagePolicy_RequiresExactDelegatedScope(
        bool authenticated,
        string? scopes,
        string? role,
        bool expectedSuccess)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddAuthorizationCore(options =>
        {
            options.AddPolicy(NostroAuthorization.ManagePolicy, policy =>
            {
                policy.AddAuthenticationSchemes(
                    JwtBearerDefaults.AuthenticationScheme,
                    NostroAuthorization.EntraScheme);
                policy.RequireAuthenticatedUser();
                policy.RequireAssertion(context => NostroAuthorization.HasManageScope(context.User));
            });
        });

        await using var provider = services.BuildServiceProvider();
        var authorization = provider.GetRequiredService<IAuthorizationService>();
        var claims = new List<Claim>();
        if (scopes is not null)
        {
            claims.Add(new Claim("scp", scopes));
        }

        if (role is not null)
        {
            claims.Add(new Claim("roles", role));
        }

        var identity = new ClaimsIdentity(claims, authenticated ? "Test" : null);
        var principal = new ClaimsPrincipal(identity);

        var result = await authorization.AuthorizeAsync(principal, null, NostroAuthorization.ManagePolicy);

        Assert.Equal(expectedSuccess, result.Succeeded);
    }

    [Theory]
    [InlineData(nameof(NostroAccountController.ValidateNostroAccount), true)]
    [InlineData(nameof(NostroAccountController.AssignNostroAccount), true)]
    [InlineData(nameof(NostroAccountController.GetNostroAccountStatus), false)]
    public void NostroActions_ApplyManagePolicyOnlyWhereRequired(string actionName, bool expected)
    {
        var requiresScope = NostroManageAuthorizationConvention.RequiresManageScope(
            typeof(NostroAccountController),
            actionName);

        Assert.Equal(expected, requiresScope);
    }

    [Theory]
    [InlineData(typeof(NostroAccountController), true)]
    [InlineData(typeof(NostroRailsController), true)]
    [InlineData(typeof(NostroPaymentAuthorizationController), true)]
    [InlineData(typeof(HealthController), false)]
    public void NostroControllers_ApplyIsolatedAccessPolicy(Type controllerType, bool expected)
    {
        Assert.Equal(expected, NostroManageAuthorizationConvention.RequiresNostroAccess(controllerType));
    }

    [Theory]
    [InlineData(typeof(NostroAccountController))]
    [InlineData(typeof(NostroRailsController))]
    [InlineData(typeof(NostroPaymentAuthorizationController))]
    public void NostroControllers_DeclareExplicitAccessPolicy(Type controllerType)
    {
        var authorize = Assert.Single(controllerType.GetCustomAttributes(typeof(AuthorizeAttribute), true));

        Assert.Equal(NostroAuthorization.AccessPolicy, ((AuthorizeAttribute)authorize).Policy);
    }

    [Fact]
    public async Task NostroManagePolicy_UsesKoreNetAndEntraSchemes()
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddAuthorizationCore(options =>
        {
            options.AddPolicy(NostroAuthorization.ManagePolicy, policy =>
            {
                policy.AddAuthenticationSchemes(
                    JwtBearerDefaults.AuthenticationScheme,
                    NostroAuthorization.EntraScheme);
                policy.RequireAuthenticatedUser();
                policy.RequireAssertion(context => NostroAuthorization.HasManageScope(context.User));
            });
        });

        await using var provider = services.BuildServiceProvider();
        var policyProvider = provider.GetRequiredService<IAuthorizationPolicyProvider>();
        var policy = await policyProvider.GetPolicyAsync(NostroAuthorization.ManagePolicy);

        Assert.NotNull(policy);
        Assert.Equal(
            [JwtBearerDefaults.AuthenticationScheme, NostroAuthorization.EntraScheme],
            policy.AuthenticationSchemes);
    }


    [Theory]
    [InlineData(false, null, null, null, false)]
    [InlineData(true, null, null, null, true)]
    [InlineData(true, "client-1", null, "client-1", false)]
    [InlineData(true, "client-1", "Auditor.Read", null, false)]
    [InlineData(true, "client-1", "Auditor.Read", "other-client", false)]
    [InlineData(true, "client-1", "Auditor.Read", "client-1", true)]
    [InlineData(true, "client-1", "Other.Role", "client-1", false)]
    public void HasEscrowReadAccess_RestrictsAppOnlyMachineCallers(
        bool authenticated,
        string? appId,
        string? role,
        string? allowedClientIds,
        bool expected)
    {
        var claims = new List<Claim>();
        if (appId is not null)
        {
            claims.Add(new Claim("idtyp", "app"));
            claims.Add(new Claim("appid", appId));
        }

        if (role is not null)
        {
            claims.Add(new Claim("roles", role));
        }

        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            claims,
            authenticated ? NostroAuthorization.EntraScheme : null));

        Assert.Equal(expected, NostroAuthorization.HasEscrowReadAccess(principal, allowedClientIds));
    }

    [Fact]
    public void HasEscrowReadAccess_DelegatedEntraCaller_IsNotTreatedAsClientCredentialMachine()
    {
        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            new[]
            {
                new Claim("azp", "client-1"),
                new Claim("scp", "openid profile")
            },
            NostroAuthorization.EntraScheme));

        Assert.True(NostroAuthorization.HasEscrowReadAccess(principal, null));
    }

    [Theory]
    [InlineData(null, "f6a77858-9d43-4d13-9978-722eefd7558f")]
    [InlineData("", "f6a77858-9d43-4d13-9978-722eefd7558f")]
    [InlineData("first, second", "first|second")]
    public void ParseAudiences_UsesConfiguredAllowList(string? configured, string expected)
    {
        Assert.Equal(expected, string.Join('|', NostroAuthorization.ParseAudiences(configured)));
    }
}