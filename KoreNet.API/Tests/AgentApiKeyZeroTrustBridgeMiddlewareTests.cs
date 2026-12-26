using System.Security.Claims;
using KoreNet.API.Auth;
using KoreNet.API.Authorization;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class AgentApiKeyZeroTrustBridgeMiddlewareTests
{
    [Fact]
    public async Task OptedInEndpoint_AuthenticatesAgentApiKeyBeforeNextMiddleware()
    {
        var context = CreateContext("Bearer,AgentApiKey");
        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            new[] { new Claim("permission", "hub.read") },
            AgentApiKeyAuthenticationHandler.SchemeName));
        var authentication = new Mock<IAuthenticationService>();
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                AgentApiKeyAuthenticationHandler.SchemeName))
            .ReturnsAsync(AuthenticateResult.Success(new AuthenticationTicket(
                principal,
                AgentApiKeyAuthenticationHandler.SchemeName)));
        var observedPrincipal = new ClaimsPrincipal();
        var middleware = new AgentApiKeyZeroTrustBridgeMiddleware(
            nextContext =>
            {
                observedPrincipal = nextContext.User;
                return Task.CompletedTask;
            },
            NullLogger<AgentApiKeyZeroTrustBridgeMiddleware>.Instance);

        await middleware.InvokeAsync(context, authentication.Object);

        Assert.Same(principal, observedPrincipal);
        authentication.VerifyAll();
    }

    [Fact]
    public async Task EndpointWithoutAgentApiKeyScheme_DoesNotInvokeAgentAuthentication()
    {
        var context = CreateContext("Bearer");
        var authentication = new Mock<IAuthenticationService>(MockBehavior.Strict);
        var middleware = new AgentApiKeyZeroTrustBridgeMiddleware(
            _ => Task.CompletedTask,
            NullLogger<AgentApiKeyZeroTrustBridgeMiddleware>.Instance);

        await middleware.InvokeAsync(context, authentication.Object);

        authentication.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task OptedInEndpoint_AuthenticatesEntraBeforeNextMiddleware()
    {
        var context = CreateContext($"Bearer,{NostroAuthorization.EntraScheme}");
        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            new[]
            {
                new Claim("idtyp", "app"),
                new Claim("iat", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString())
            },
            NostroAuthorization.EntraScheme));
        var authentication = new Mock<IAuthenticationService>();
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                AgentApiKeyAuthenticationHandler.SchemeName))
            .ReturnsAsync(AuthenticateResult.NoResult());
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                ServiceAuthAuthenticationHandler.SchemeName))
            .ReturnsAsync(AuthenticateResult.NoResult());
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                LickAuthenticationHandler.SchemeName))
            .ReturnsAsync(AuthenticateResult.NoResult());
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                NostroAuthorization.EntraScheme))
            .ReturnsAsync(AuthenticateResult.Success(new AuthenticationTicket(
                principal,
                NostroAuthorization.EntraScheme)));
        var observedPrincipal = new ClaimsPrincipal();
        var middleware = new AgentApiKeyZeroTrustBridgeMiddleware(
            nextContext =>
            {
                observedPrincipal = nextContext.User;
                return Task.CompletedTask;
            },
            NullLogger<AgentApiKeyZeroTrustBridgeMiddleware>.Instance);

        await middleware.InvokeAsync(context, authentication.Object);

        Assert.Same(principal, observedPrincipal);
        authentication.VerifyAll();
    }

    [Fact]
    public async Task EscrowReadPolicyEndpoint_AuthenticatesEntraBeforeNextMiddleware()
    {
        var context = CreateContext(null, NostroAuthorization.EscrowReadPolicy);
        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            new[]
            {
                new Claim("idtyp", "app"),
                new Claim("iat", DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString())
            },
            NostroAuthorization.EntraScheme));
        var authentication = new Mock<IAuthenticationService>();
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                AgentApiKeyAuthenticationHandler.SchemeName))
            .ReturnsAsync(AuthenticateResult.NoResult());
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                ServiceAuthAuthenticationHandler.SchemeName))
            .ReturnsAsync(AuthenticateResult.NoResult());
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                LickAuthenticationHandler.SchemeName))
            .ReturnsAsync(AuthenticateResult.NoResult());
        authentication
            .Setup(service => service.AuthenticateAsync(
                context,
                NostroAuthorization.EntraScheme))
            .ReturnsAsync(AuthenticateResult.Success(new AuthenticationTicket(
                principal,
                NostroAuthorization.EntraScheme)));
        var observedPrincipal = new ClaimsPrincipal();
        var middleware = new AgentApiKeyZeroTrustBridgeMiddleware(
            nextContext =>
            {
                observedPrincipal = nextContext.User;
                return Task.CompletedTask;
            },
            NullLogger<AgentApiKeyZeroTrustBridgeMiddleware>.Instance);

        await middleware.InvokeAsync(context, authentication.Object);

        Assert.Same(principal, observedPrincipal);
        authentication.VerifyAll();
    }

    private static DefaultHttpContext CreateContext(string? authenticationSchemes, string? policy = null)
    {
        var context = new DefaultHttpContext();
        context.SetEndpoint(new Endpoint(
            _ => Task.CompletedTask,
            new EndpointMetadataCollection(new AuthorizeAttribute
            {
                AuthenticationSchemes = authenticationSchemes,
                Policy = policy
            }),
            "test endpoint"));
        return context;
    }
}