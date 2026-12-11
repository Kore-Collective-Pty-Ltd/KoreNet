using System.Security.Claims;
using System.Text;
using Common.Fabric.Messaging;
using Common.Fabric.Security;
using InspectorGadget.Module.Security;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace InspectorGadget.Module.Tests;

public sealed class BenjiiWindowAuthenticationTests
{
    private const string Tenant = "c44685be-fd01-4433-a3b6-c46d3e11b82c";

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task AuthorizedDelegatedUserGetsServerSignatureAndUnchangedBody(bool plan)
    {
        var fixture = Create(plan);
        await fixture.Middleware.InvokeAsync(fixture.Context, fixture.Configuration, fixture.Authentication, fixture.Bus);
        Assert.True(fixture.Called());
        Assert.Equal(plan ? "{\"directive\":\"read status\"}" : "", fixture.Signer.Body);
        Assert.Equal("server-signature", fixture.Context.Request.Headers["x-lick-sig"]);
        Assert.Equal("true", fixture.Context.Request.Headers["x-quantum-handshake"]);
        Assert.Equal(0, fixture.Context.Request.Body.Position);
        Assert.Equal(BenjiiWindowAuthentication.Scheme, fixture.Authentication.RequestedScheme);
        Assert.Empty(fixture.Bus.Events);
    }

    [Theory]
    [InlineData("tenant")]
    [InlineData("role")]
    [InlineData("scope")]
    [InlineData("app")]
    [InlineData("unsigned")]
    public async Task InvalidPrincipalNeverReceivesServerSignature(string invalid)
    {
        var fixture = Create(false, invalid);
        await fixture.Middleware.InvokeAsync(fixture.Context, fixture.Configuration, fixture.Authentication, fixture.Bus);
        Assert.False(fixture.Called());
        Assert.Null(fixture.Signer.Body);
        Assert.Equal(invalid == "unsigned" ? 401 : 403, fixture.Context.Response.StatusCode);
        Assert.Single(fixture.Bus.Events);
        Assert.Equal("korenet-vault-errors", fixture.Bus.Events[0]);
    }

    [Fact]
    public async Task MissingConfigurationFailsClosedBeforeAuthentication()
    {
        var fixture = Create(false);
        await fixture.Middleware.InvokeAsync(fixture.Context, new ConfigurationBuilder().Build(), fixture.Authentication, fixture.Bus);
        Assert.Equal(503, fixture.Context.Response.StatusCode);
        Assert.Null(fixture.Authentication.RequestedScheme);
        Assert.Null(fixture.Signer.Body);
        Assert.False(fixture.Called());
    }

    [Fact]
    public async Task UnrelatedRoutesNeverReceiveAutomaticSignatures()
    {
        var fixture = Create(false);
        fixture.Context.Request.Path = "/api/v1/integration/sentinel/status";
        await fixture.Middleware.InvokeAsync(fixture.Context, fixture.Configuration, fixture.Authentication, fixture.Bus);
        Assert.True(fixture.Called());
        Assert.Null(fixture.Authentication.RequestedScheme);
        Assert.Null(fixture.Signer.Body);
    }

    [Fact]
    public async Task CookieOnlyRequestsContinueToExistingLickEnforcement()
    {
        var fixture = Create(false);
        fixture.Context.Request.Headers.Remove("Authorization");
        await fixture.Middleware.InvokeAsync(fixture.Context, fixture.Configuration, fixture.Authentication, fixture.Bus);
        Assert.True(fixture.Called());
        Assert.Null(fixture.Signer.Body);
        Assert.False(fixture.Context.Request.Headers.ContainsKey("x-lick-sig"));
    }

    private static Fixture Create(bool plan, string? invalid = null)
    {
        var signer = new Signer();
        var services = new ServiceCollection().AddSingleton<ILickSigner>(signer).BuildServiceProvider();
        var context = new DefaultHttpContext { RequestServices = services };
        context.Request.Path = plan ? "/api/v1/integration/benjii-prime/plan" : "/api/v1/integration/benjii-prime/status";
        context.Request.Method = plan ? "POST" : "GET";
        context.Request.Headers.Authorization = "Bearer isolated-test-token";
        context.Request.Body = new MemoryStream(Encoding.UTF8.GetBytes(plan ? "{\"directive\":\"read status\"}" : ""));
        context.Response.Body = new MemoryStream();
        var claims = new[]
        {
            new Claim("tid", invalid == "tenant" ? Guid.NewGuid().ToString() : Tenant),
            new Claim("oid", Guid.NewGuid().ToString()),
            new Claim("roles", invalid == "role" ? "other" : plan ? "Benjii.Plan" : "Benjii.Read"),
            new Claim("scp", invalid == "scope" ? "other" : "Benjii.Access"),
            new Claim("idtyp", invalid == "app" ? "app" : "user")
        };
        var principal = new ClaimsPrincipal(new ClaimsIdentity(claims, "validated-test", "oid", "roles"));
        var authentication = new Authentication(invalid == "unsigned" ? AuthenticateResult.Fail("invalid")
            : AuthenticateResult.Success(new AuthenticationTicket(principal, BenjiiWindowAuthentication.Scheme)));
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Benjii:BrowserAuthentication:TenantId"] = Tenant,
            ["Benjii:BrowserAuthentication:Audience"] = "configured-audience",
            ["Benjii:BrowserAuthentication:ReadRole"] = "Benjii.Read",
            ["Benjii:BrowserAuthentication:PlanRole"] = "Benjii.Plan",
            ["Benjii:BrowserAuthentication:DelegatedScope"] = "Benjii.Access"
        }).Build();
        var called = false;
        var middleware = new BenjiiWindowAuthenticationMiddleware(_ => { called = true; return Task.CompletedTask; },
            NullLogger<BenjiiWindowAuthenticationMiddleware>.Instance);
        return new Fixture(context, configuration, authentication, new Bus(), signer, middleware, () => called);
    }

    private sealed record Fixture(DefaultHttpContext Context, IConfiguration Configuration, Authentication Authentication,
        Bus Bus, Signer Signer, BenjiiWindowAuthenticationMiddleware Middleware, Func<bool> Called);

    private sealed class Signer : ILickSigner
    {
        public string? Body { get; private set; }
        public string Sign(string body, long timestamp) { Body = body; return "server-signature"; }
        public bool Verify(string body, long timestamp, string signature) => signature == "server-signature";
    }

    private sealed class Authentication(AuthenticateResult result) : Microsoft.AspNetCore.Authentication.IAuthenticationService
    {
        public string? RequestedScheme { get; private set; }
        public Task<AuthenticateResult> AuthenticateAsync(HttpContext context, string? scheme) { RequestedScheme = scheme; return Task.FromResult(result); }
        public Task ChallengeAsync(HttpContext context, string? scheme, AuthenticationProperties? properties) => throw new NotSupportedException();
        public Task ForbidAsync(HttpContext context, string? scheme, AuthenticationProperties? properties) => throw new NotSupportedException();
        public Task SignInAsync(HttpContext context, string? scheme, ClaimsPrincipal principal, AuthenticationProperties? properties) => throw new NotSupportedException();
        public Task SignOutAsync(HttpContext context, string? scheme, AuthenticationProperties? properties) => throw new NotSupportedException();
    }

    private sealed class Bus : IMessageBus
    {
        public List<string> Events { get; } = [];
        public Task PublishAsync<T>(string topic, T message) { Events.Add(topic); return Task.CompletedTask; }
        public Task<T?> RequestAsync<T>(string topic, object request) where T : class => throw new NotSupportedException();
        public Task SubscribeAsync<T>(string topic, Func<T, Task> handler) => throw new NotSupportedException();
        public Task SubscribeToTopicAsync<T>(string topic, string subscription, Func<T, Task> handler) => SubscribeAsync(topic, handler);
        public Task PublishVaultOperationAsync(string vaultId, string operation, object data) => throw new NotSupportedException();
        public Task PublishSecurityEventAsync(string eventType, object data) => throw new NotSupportedException();
    }
}