using System.Security.Claims;
using KoreNet.API.Authorization;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Authorization;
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
}