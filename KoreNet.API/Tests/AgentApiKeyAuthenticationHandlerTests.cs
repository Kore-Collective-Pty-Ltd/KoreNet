using System.Security.Claims;
using System.Text.Encodings.Web;
using KoreNet.API.Auth;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace KoreNet.API.Tests;

public class AgentApiKeyAuthenticationHandlerTests
{
    private const string Key = "test-agent-key-1234567890";
    private const string SecondKey = "test-agent-key-second-0987654321";

    private static async Task<AgentApiKeyAuthenticationHandler> CreateHandlerAsync(HttpContext context)
        => await CreateHandlerAsync(context, Key);

    private static async Task<AgentApiKeyAuthenticationHandler> CreateHandlerAsync(HttpContext context, string agentAuthKey)
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { ["AgentAuthKey"] = agentAuthKey })
            .Build();

        var handler = new AgentApiKeyAuthenticationHandler(
            new StaticOptionsMonitor(),
            NullLoggerFactory.Instance,
            UrlEncoder.Default,
            config);

        var scheme = new AuthenticationScheme(
            AgentApiKeyAuthenticationHandler.SchemeName,
            displayName: null,
            handlerType: typeof(AgentApiKeyAuthenticationHandler));

        await handler.InitializeAsync(scheme, context);
        return handler;
    }

    private static HttpContext ContextWithHeader(string name, string value)
    {
        var context = new DefaultHttpContext();
        context.Request.Headers[name] = value;
        return context;
    }

    [Fact]
    public async Task AuthorizationBearer_WithMatchingKey_Authenticates()
    {
        // M365 Copilot ApiKeyPluginVault sends the vault key as "Authorization: Bearer <key>".
        var handler = await CreateHandlerAsync(ContextWithHeader("Authorization", $"Bearer {Key}"));

        var result = await handler.AuthenticateAsync();

        Assert.True(result.Succeeded);
        Assert.Equal(AgentApiKeyAuthenticationHandler.SchemeName, result.Principal!.Identity!.AuthenticationType);
        Assert.Equal("agent-api-key", result.Principal.FindFirstValue("auth_method"));
        Assert.Equal("agent-hub-readonly", result.Principal!.FindFirstValue(ClaimTypes.Role));
        Assert.Equal("hub.read", result.Principal.FindFirstValue("permission"));
    }

    [Fact]
    public async Task AuthorizationBearer_WithWrongKey_DoesNotAuthenticate()
    {
        // A real JWT (or any non-matching Bearer value) must NOT authenticate here so the
        // Bearer JWT scheme keeps its turn; the handler returns NoResult (no Failure).
        var handler = await CreateHandlerAsync(ContextWithHeader("Authorization", "Bearer some.other.jwt"));

        var result = await handler.AuthenticateAsync();

        Assert.False(result.Succeeded);
        Assert.Null(result.Failure);
    }

    [Theory]
    [InlineData(SecondKey)]
    [InlineData(Key)]
    public async Task CommaSeparatedKeys_AuthenticateEitherValue(string presented)
    {
        // The gateway and the M365 vault registration may hold different secrets.
        var handler = await CreateHandlerAsync(
            ContextWithHeader("Authorization", $"Bearer {presented}"),
            $"{Key},{SecondKey}");

        var result = await handler.AuthenticateAsync();

        Assert.True(result.Succeeded);
        Assert.Equal("agent-hub-readonly", result.Principal!.FindFirstValue(ClaimTypes.Role));
    }

    [Fact]
    public async Task CommaSeparatedKeys_StillRejectNonMatchingValue()
    {
        var handler = await CreateHandlerAsync(
            ContextWithHeader("Authorization", "Bearer neither-of-them"),
            $"{Key},{SecondKey}");

        var result = await handler.AuthenticateAsync();

        Assert.False(result.Succeeded);
        Assert.Null(result.Failure);
    }

    [Fact]
    public async Task XApiKeyHeader_WithMatchingKey_StillAuthenticates()
    {
        // Pre-existing canonical header behaviour must be preserved.
        var handler = await CreateHandlerAsync(ContextWithHeader("X-Api-Key", Key));

        var result = await handler.AuthenticateAsync();

        Assert.True(result.Succeeded);
        Assert.Equal("agent-hub-readonly", result.Principal!.FindFirstValue(ClaimTypes.Role));
    }

    [Fact]
    public async Task NoCredential_ReturnsNoResult()
    {
        var handler = await CreateHandlerAsync(new DefaultHttpContext());

        var result = await handler.AuthenticateAsync();

        Assert.False(result.Succeeded);
        Assert.Null(result.Failure);
    }

    private sealed class StaticOptionsMonitor : IOptionsMonitor<AuthenticationSchemeOptions>
    {
        private readonly AuthenticationSchemeOptions _options = new();

        public AuthenticationSchemeOptions CurrentValue => _options;

        public AuthenticationSchemeOptions Get(string? name) => _options;

        public IDisposable? OnChange(Action<AuthenticationSchemeOptions, string?> listener) => null;
    }
}
