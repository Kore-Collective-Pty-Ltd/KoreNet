using System.Security.Claims;
using KoreNet.API.Auth;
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

    private static DefaultHttpContext CreateContext(string authenticationSchemes)
    {
        var context = new DefaultHttpContext();
        context.SetEndpoint(new Endpoint(
            _ => Task.CompletedTask,
            new EndpointMetadataCollection(new AuthorizeAttribute
            {
                AuthenticationSchemes = authenticationSchemes
            }),
            "test endpoint"));
        return context;
    }
}