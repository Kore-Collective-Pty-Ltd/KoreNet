using System.Security.Claims;
using System.Text.Encodings.Web;
using KoreNet.API.Auth;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Primitives;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class SovereignHealthProbeAuthenticationTests
{
    private const string Key = "unit-test-only-health-probe-key-0123456789";

    private static async Task<(AuthenticateResult Result, KeySource Source)> Authenticate(
        string method = "GET", string path = SovereignHealthProbeAuthenticationHandler.HealthPath,
        string? presented = Key, string? expected = Key, string header = SovereignHealthProbeAuthenticationHandler.HeaderName,
        string pathBase = "")
    {
        var context = new DefaultHttpContext();
        context.Request.Method = method;
        context.Request.Path = path;
        context.Request.PathBase = pathBase;
        if (presented is not null)
            context.Request.Headers[header] = presented;
        var source = new KeySource(expected);
        var handler = new SovereignHealthProbeAuthenticationHandler(
            new StaticOptionsMonitor(), NullLoggerFactory.Instance, UrlEncoder.Default, source);
        await handler.InitializeAsync(new AuthenticationScheme(
            SovereignHealthProbeAuthenticationHandler.SchemeName, null, typeof(SovereignHealthProbeAuthenticationHandler)), context);
        return (await handler.AuthenticateAsync(), source);
    }

    [Fact]
    public async Task ValidKeyAuthenticatesWithHealthPermissionOnly()
    {
        var (result, _) = await Authenticate();
        Assert.True(result.Succeeded);
        Assert.Equal("sovereign.health.read", result.Principal!.FindFirstValue("permission"));
        Assert.DoesNotContain(result.Principal.Claims, c => c.Type == ClaimTypes.Role);
        Assert.Equal(3, result.Principal.Claims.Count());
    }

    [Theory]
    [InlineData(null, Key)]
    [InlineData("", Key)]
    [InlineData("wrong-key", Key)]
    [InlineData(Key, null)]
    [InlineData(Key, "")]
    public async Task MissingWrongOrUnavailableKeyIsDenied(string? presented, string? expected)
    {
        var (result, _) = await Authenticate(presented: presented, expected: expected);
        Assert.False(result.Succeeded);
    }

    [Theory]
    [InlineData("POST", "/api/v1/sovereign/stack/health")]
    [InlineData("HEAD", "/api/v1/sovereign/stack/health")]
    [InlineData("GET", "/api/v1/sovereign/stack/health/")]
    [InlineData("GET", "/api/v1/sovereign/stack/health/anything")]
    [InlineData("GET", "/api/v1/sovereign/stack")]
    [InlineData("GET", "/api/v1/sovereign/stack/readiness")]
    [InlineData("POST", "/api/universal/ledger/post")]
    [InlineData("GET", "/api/v1/mcp")]
    [InlineData("POST", "/api/v1/sovereign/stack/activate")]
    public async Task OtherPathsAndMethodsNeverResolveTheKey(string method, string path)
    {
        var (result, source) = await Authenticate(method, path);
        Assert.False(result.Succeeded);
        Assert.Equal(0, source.Calls);
    }

    [Theory]
    [InlineData("Authorization")]
    [InlineData("X-Api-Key")]
    [InlineData("X-Service-Key")]
    public async Task OtherCredentialHeadersAreNotAccepted(string header)
    {
        var (result, source) = await Authenticate(header: header);
        Assert.False(result.Succeeded);
        Assert.Equal(0, source.Calls);
    }

    [Fact]
    public async Task PathBaseCannotExtendCredentialScope()
    {
        var (result, source) = await Authenticate(pathBase: "/other-service");
        Assert.False(result.Succeeded);
        Assert.Equal(0, source.Calls);
    }

    [Fact]
    public void ProbeSchemeIsOptedInOnlyOnHealthAction()
    {
        var type = typeof(SovereignGlobalStackController);
        Assert.DoesNotContain(type.GetCustomAttributes(typeof(AuthorizeAttribute), true).Cast<AuthorizeAttribute>(),
            a => a.AuthenticationSchemes?.Contains(SovereignHealthProbeAuthenticationHandler.SchemeName) == true);
        var optedIn = type.GetMethods().Where(m => m.GetCustomAttributes(typeof(AuthorizeAttribute), true)
            .Cast<AuthorizeAttribute>().Any(a => a.AuthenticationSchemes?.Contains(SovereignHealthProbeAuthenticationHandler.SchemeName) == true));
        Assert.Equal(new[] { "Health" }, optedIn.Select(m => m.Name));
    }

    private sealed class KeySource(string? key) : ISovereignHealthProbeKeySource
    {
        public int Calls { get; private set; }
        public Task<string?> GetKeyAsync(CancellationToken ct)
        {
            Calls++;
            return Task.FromResult(key);
        }
    }

    private sealed class StaticOptionsMonitor : IOptionsMonitor<AuthenticationSchemeOptions>
    {
        public AuthenticationSchemeOptions CurrentValue { get; } = new();
        public AuthenticationSchemeOptions Get(string? name) => CurrentValue;
        public IDisposable? OnChange(Action<AuthenticationSchemeOptions, string?> listener) => null;
    }
}
