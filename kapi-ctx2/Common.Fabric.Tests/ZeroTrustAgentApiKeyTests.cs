using System.Net;
using System.Security.Claims;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests;

public sealed class ZeroTrustAgentApiKeyTests
{
    [Theory]
    [InlineData("", false)]
    [InlineData("forged", false)]
    [InlineData("forged", true)]
    public async Task LickHeadersCannotBypassAuthenticationOrSessionAge(string signature, bool staleSession)
    {
        var principal = staleSession
            ? new ClaimsPrincipal(new ClaimsIdentity(new[]
            {
                new Claim("auth_time", DateTimeOffset.UtcNow.AddDays(-1).ToUnixTimeSeconds().ToString()),
                new Claim("mfa_verified", "true")
            }, "Bearer"))
            : new ClaimsPrincipal();
        var context = CreateContext("Bearer", principal);
        context.Request.Headers["x-lick-ts"] = "123";
        context.Request.Headers["x-lick-sig"] = signature;
        var nextCalled = false;
        var middleware = CreateMiddleware(_ =>
        {
            nextCalled = true;
            return Task.CompletedTask;
        });

        await middleware.InvokeAsync(context);

        Assert.False(nextCalled);
        Assert.Contains(context.Response.StatusCode, new[] { StatusCodes.Status401Unauthorized, StatusCodes.Status403Forbidden });
    }

    [Fact]
    public async Task ExactReadOnlyAgentPrincipal_OnOptedInEndpoint_IsAccepted()
    {
        var context = CreateContext("Bearer,AgentApiKey", CreateAgentPrincipal());
        var nextCalled = false;
        var middleware = CreateMiddleware(_ =>
        {
            nextCalled = true;
            return Task.CompletedTask;
        });

        await middleware.InvokeAsync(context);

        Assert.True(nextCalled);
        Assert.Equal(StatusCodes.Status200OK, context.Response.StatusCode);
    }

    [Fact]
    public async Task AgentPrincipal_OnBearerOnlyEndpoint_IsDenied()
    {
        var context = CreateContext("Bearer", CreateAgentPrincipal());
        var nextCalled = false;
        var middleware = CreateMiddleware(_ =>
        {
            nextCalled = true;
            return Task.CompletedTask;
        });

        await middleware.InvokeAsync(context);

        Assert.False(nextCalled);
        Assert.Contains(context.Response.StatusCode, new[]
        {
            StatusCodes.Status401Unauthorized,
            StatusCodes.Status403Forbidden
        });
    }

    [Fact]
    public async Task AgentPrincipal_MissingHubPermission_IsDenied()
    {
        var claims = CreateAgentPrincipal().Claims
            .Where(claim => claim.Type != "permission");
        var context = CreateContext(
            "Bearer,AgentApiKey",
            new ClaimsPrincipal(new ClaimsIdentity(claims, "AgentApiKey")));
        var nextCalled = false;
        var middleware = CreateMiddleware(_ =>
        {
            nextCalled = true;
            return Task.CompletedTask;
        });

        await middleware.InvokeAsync(context);

        Assert.False(nextCalled);
        Assert.Contains(context.Response.StatusCode, new[]
        {
            StatusCodes.Status401Unauthorized,
            StatusCodes.Status403Forbidden
        });
    }

    [Theory]
    [InlineData("bearer", "agent-hub-readonly", "hub.read")]
    [InlineData("agent-api-key", "admin", "hub.read")]
    [InlineData("agent-api-key", "agent-hub-readonly", "hub.write")]
    public async Task AgentPrincipal_WithSpoofedClaims_IsDenied(
        string authMethod,
        string role,
        string permission)
    {
        var principal = new ClaimsPrincipal(new ClaimsIdentity(
            new[]
            {
                new Claim("auth_method", authMethod),
                new Claim(ClaimTypes.Role, role),
                new Claim("permission", permission)
            },
            "AgentApiKey"));
        var context = CreateContext("Bearer,AgentApiKey", principal);
        var nextCalled = false;
        var middleware = CreateMiddleware(_ =>
        {
            nextCalled = true;
            return Task.CompletedTask;
        });

        await middleware.InvokeAsync(context);

        Assert.False(nextCalled);
        Assert.Contains(context.Response.StatusCode, new[]
        {
            StatusCodes.Status401Unauthorized,
            StatusCodes.Status403Forbidden
        });
    }

    [Fact]
    public async Task OptedInEndpoint_WithoutAuthenticatedPrincipal_IsDenied()
    {
        var context = CreateContext("Bearer,AgentApiKey", new ClaimsPrincipal());
        var middleware = CreateMiddleware(_ => Task.CompletedTask);

        await middleware.InvokeAsync(context);

        Assert.Equal(StatusCodes.Status403Forbidden, context.Response.StatusCode);
    }

    private static ZeroTrustMiddleware CreateMiddleware(RequestDelegate next)
    {
        var security = new Mock<IMilitaryGradeSecurity>();
        security
            .Setup(service => service.LogSecurityEventAsync(
                It.IsAny<string>(),
                It.IsAny<string>(),
                It.IsAny<SecurityLevel>()))
            .Returns(Task.CompletedTask);

        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["ZeroTrust:Enabled"] = "true",
                ["ZeroTrust:UniversalMtlsEnabled"] = "false",
                ["ZeroTrust:TrustedCIDRs:0"] = "10.224.0.0/16"
            })
            .Build();

        return new ZeroTrustMiddleware(
            next,
            NullLogger<ZeroTrustMiddleware>.Instance,
            security.Object,
            configuration);
    }

    private static DefaultHttpContext CreateContext(
        string authenticationSchemes,
        ClaimsPrincipal principal)
    {
        var context = new DefaultHttpContext
        {
            User = principal
        };
        context.Connection.RemoteIpAddress = IPAddress.Parse("203.0.113.10");
        context.Request.Path = "/api/v1/mcp";
        context.SetEndpoint(new Endpoint(
            _ => Task.CompletedTask,
            new EndpointMetadataCollection(new AuthorizeAttribute
            {
                AuthenticationSchemes = authenticationSchemes
            }),
            "test endpoint"));
        return context;
    }

    private static ClaimsPrincipal CreateAgentPrincipal() =>
        new(new ClaimsIdentity(
            new[]
            {
                new Claim(ClaimTypes.Name, "korenet-agent-hub"),
                new Claim("auth_method", "agent-api-key"),
                new Claim(ClaimTypes.Role, "agent-hub-readonly"),
                new Claim("permission", "hub.read")
            },
            "AgentApiKey"));
}