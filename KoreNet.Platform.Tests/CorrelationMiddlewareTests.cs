using System.Security.Claims;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Options;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Hosting;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class CorrelationMiddlewareTests
{
    private static async Task<CorrelationContext> RunAsync(
        HttpContext http,
        PlatformSecurityOptions? security = null)
    {
        var middleware = new CorrelationMiddleware(_ => Task.CompletedTask, Options.Create(security ?? new PlatformSecurityOptions()));
        await middleware.InvokeAsync(http);
        return (CorrelationContext)http.Items[CorrelationMiddleware.ItemsKey]!;
    }

    private static HttpContext Authenticated(params Claim[] claims)
    {
        var http = new DefaultHttpContext();
        http.User = new ClaimsPrincipal(new ClaimsIdentity(claims, authenticationType: "Test"));
        return http;
    }

    [Fact]
    public async Task Generates_and_echoes_a_correlation_id_when_absent()
    {
        var http = new DefaultHttpContext();
        var ctx = await RunAsync(http);

        Assert.False(string.IsNullOrWhiteSpace(ctx.CorrelationId));
        Assert.Equal(ctx.CorrelationId, http.Response.Headers["X-Correlation-Id"].ToString());
    }

    [Fact]
    public async Task Honors_inbound_correlation_and_causation_headers()
    {
        var http = new DefaultHttpContext();
        http.Request.Headers["X-Correlation-Id"] = "corr-1";
        http.Request.Headers["X-Causation-Id"] = "cause-1";
        http.Request.Headers["X-Tenant-Id"] = "acme";

        var ctx = await RunAsync(http);

        Assert.Equal("corr-1", ctx.CorrelationId);
        Assert.Equal("cause-1", ctx.CausationId);
        Assert.Equal("acme", ctx.TenantId);
        Assert.Equal("corr-1", http.Response.Headers["X-Correlation-Id"].ToString());
    }

    [Fact]
    public async Task Unauthenticated_request_is_anonymous_with_no_permissions()
    {
        var ctx = await RunAsync(new DefaultHttpContext());

        Assert.Same(PlatformPrincipal.Anonymous, ctx.Principal);
        Assert.Empty(ctx.Principal.Permissions);
    }

    [Fact]
    public async Task Projects_rbac_roles_permissions_and_scopes_from_claims()
    {
        var http = Authenticated(
            new Claim(ClaimTypes.Role, "admin"),
            new Claim("permissions", "invoice.read"),
            new Claim("scope", "tools.exec finance.read"),
            new Claim("oid", "user-123"),
            new Claim("tid", "acme"));

        var ctx = await RunAsync(http);

        Assert.Equal("user-123", ctx.Principal.Id);
        Assert.Equal("acme", ctx.Principal.TenantId);
        Assert.Contains("admin", ctx.Principal.Roles);
        Assert.Contains("invoice.read", ctx.Principal.Permissions);
        Assert.Contains("tools.exec", ctx.Principal.Permissions);
        Assert.Contains("finance.read", ctx.Principal.Permissions);
    }

    [Fact]
    public async Task Projects_abac_attributes_from_configured_claims_and_prefix()
    {
        var http = Authenticated(
            new Claim("oid", "user-9"),
            new Claim("clearance", "secret"),
            new Claim("attr_region", "eu"));

        var security = new PlatformSecurityOptions();
        security.AbacClaimTypes.Add("clearance");

        var ctx = await RunAsync(http, security);

        Assert.Equal("secret", ctx.Principal.Attributes["clearance"]);
        Assert.Equal("eu", ctx.Principal.Attributes["region"]); // attr_ prefix stripped
    }

    [Fact]
    public async Task Detects_agent_callers_from_the_agent_claim()
    {
        var http = Authenticated(new Claim("agent_id", "copilot-prime"));

        var ctx = await RunAsync(http);

        Assert.True(ctx.Principal.IsAgent);
        Assert.Equal("copilot-prime", ctx.Principal.AgentId);
    }
}
