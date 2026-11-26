using System.Linq;
using System.Reflection;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Routing;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// The settlement callback surface accepts provider-reported status and triggers fleet
/// orchestration, so no route on it may be reachable without credentials except liveness probes.
/// </summary>
public sealed class SettlementCallbackAuthorizationTests
{
    private static readonly string[] AnonymousProbeActions =
    {
        nameof(SettlementCallbacksController.Health),
        nameof(SettlementCallbacksController.Readiness),
        nameof(SettlementCallbacksController.Metrics)
    };

    [Fact]
    public void ControllerRequiresBearerOrAgentApiKeyAuthentication()
    {
        var authorization = Assert.Single(
            typeof(SettlementCallbacksController).GetCustomAttributes<AuthorizeAttribute>());

        Assert.Equal("Bearer,AgentApiKey", authorization.AuthenticationSchemes);
    }

    [Fact]
    public void OnlyLivenessProbesAreAnonymous()
    {
        var anonymousActions = typeof(SettlementCallbacksController)
            .GetMethods(BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly)
            .Where(method => method.GetCustomAttributes<AllowAnonymousAttribute>().Any())
            .Select(method => method.Name)
            .OrderBy(name => name)
            .ToArray();

        Assert.Equal(AnonymousProbeActions.OrderBy(name => name).ToArray(), anonymousActions);
    }

    /// <summary>
    /// Orchestration and settlement-status routes must never become anonymous.
    /// </summary>
    [Theory]
    [InlineData(nameof(SettlementCallbacksController.LogicAppsCallback))]
    [InlineData(nameof(SettlementCallbacksController.GfoExecute))]
    [InlineData(nameof(SettlementCallbacksController.OrchestratorExecute))]
    [InlineData(nameof(SettlementCallbacksController.CrossIntegrationSync))]
    [InlineData(nameof(SettlementCallbacksController.LickAuthenticate))]
    [InlineData(nameof(SettlementCallbacksController.UvVisibility))]
    public void StateChangingRoutesAreNotAnonymous(string actionName)
    {
        var method = typeof(SettlementCallbacksController).GetMethod(actionName);

        Assert.NotNull(method);
        Assert.Empty(method!.GetCustomAttributes<AllowAnonymousAttribute>());
        Assert.NotEmpty(method.GetCustomAttributes<HttpMethodAttribute>());
    }
}
