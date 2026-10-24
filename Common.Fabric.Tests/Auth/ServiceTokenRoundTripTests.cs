using System.Net;
using System.Security.Claims;
using System.Text;
using Common.Fabric.Auth;
using KoreNet.Common.Security;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace Common.Fabric.Tests.Auth;

/// <summary>
/// Service tokens minted by KoreNet.Common must validate against the exact contract the
/// Fabric host enforces (Common.Fabric JWT validation), carry the role the crypto relay
/// send policy checks, and fail closed when no signing secret exists.
/// </summary>
public sealed class ServiceTokenRoundTripTests
{
    private const string ConfiguredSecret = "service-token-round-trip-secret-0123456789abcdef";

    private static IConfiguration Config(string? secret = ConfiguredSecret, string? audience = null) =>
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["JwtValidation:SecretKey"] = secret,
            ["JwtValidation:Audience"] = audience,
        }).Build();

    private static ClaimsPrincipal? Validate(string token, IConfiguration config)
    {
        var options = new JwtValidationOptions();
        config.GetSection("JwtValidation").Bind(options);
        var tvp = JwtValidationOptions.CreateTokenValidationParameters(options);
        var keyBytes = JwtValidationOptions.GetKeyBytes(JwtValidationOptions.ResolveSecret(options));
        return JwtManualValidator.ValidateHmacToken(token, tvp, keyBytes);
    }

    private static bool AnySecretInEnvironment() =>
        new[] { "KORENET_JWT_SECRET", "JWT__SecretKey", "JwtValidation__SecretKey", "JWT_SECRET", "JWT_SECRET_KEY" }
            .Any(n => !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(n)));

    [Fact]
    public void RelaySenderTokenValidatesAndCarriesSendRole()
    {
        var config = Config();
        var token = new ServiceTokenIssuer(config, "korenet-api-vault-withdrawal",
            new[] { FabricServiceRoles.CryptoRelaySender }).GetToken();

        var principal = Validate(token, config);

        Assert.NotNull(principal);
        Assert.True(principal!.IsInRole(FabricServiceRoles.CryptoRelaySender));
        Assert.Equal("korenet-api-vault-withdrawal", principal.FindFirst(ClaimTypes.NameIdentifier)?.Value);
        Assert.Equal("service", principal.FindFirst("token_use")?.Value);
    }

    [Fact]
    public void ReaderTokenAuthenticatesWithoutSendRole()
    {
        var config = Config();
        var token = new ServiceTokenIssuer(config, "korenet-api-crypto-readiness", Array.Empty<string>()).GetToken();

        var principal = Validate(token, config);

        Assert.NotNull(principal);
        Assert.False(principal!.IsInRole(FabricServiceRoles.CryptoRelaySender));
    }

    [Fact]
    public void Base64PrefixedSecretRoundTrips()
    {
        if (AnySecretInEnvironment())
            return; // The environment secret takes precedence over configuration on both sides.
        var config = Config("base64:" + Convert.ToBase64String(Encoding.UTF8.GetBytes("raw-key-material-0123456789abcdef")));
        var token = new ServiceTokenIssuer(config, "svc", new[] { "r" }).GetToken();

        Assert.NotNull(Validate(token, config));
    }

    [Fact]
    public void FirstConfiguredAudienceIsUsedAndAccepted()
    {
        var config = Config(audience: "api.korenet.cloud,korenet-sovereign");
        var token = new ServiceTokenIssuer(config, "svc", Array.Empty<string>()).GetToken();

        Assert.NotNull(Validate(token, config));
    }

    [Fact]
    public void TokenSignedWithDifferentSecretIsRejected()
    {
        if (AnySecretInEnvironment())
            return;
        var token = new ServiceTokenIssuer(Config("some-other-secret-0123456789abcdef"), "svc",
            new[] { FabricServiceRoles.CryptoRelaySender }).GetToken();

        Assert.ThrowsAny<Exception>(() => Validate(token, Config()));
    }

    [Fact]
    public void MissingSecretFailsClosed()
    {
        if (AnySecretInEnvironment())
            return;
        var issuer = new ServiceTokenIssuer(Config(secret: null), "svc", Array.Empty<string>());

        var ex = Assert.Throws<InvalidOperationException>(() => issuer.GetToken());
        Assert.Contains("FAIL-CLOSED", ex.Message);
    }

    [Fact]
    public void TokenIsCachedUntilRenewalWindow()
    {
        var now = new DateTimeOffset(2026, 10, 22, 6, 0, 0, TimeSpan.Zero);
        var issuer = new ServiceTokenIssuer(Config(), "svc", Array.Empty<string>(), TimeSpan.FromMinutes(5), () => now);

        var first = issuer.GetToken();
        now = now.AddMinutes(3);
        Assert.Same(first, issuer.GetToken());

        now = now.AddMinutes(1).AddSeconds(1);
        Assert.NotEqual(first, issuer.GetToken());
    }

    [Fact]
    public async Task HandlerAddsBearerButKeepsAnExistingAuthorizationHeader()
    {
        var capture = new CaptureHandler();
        using var client = new HttpClient(new ServiceTokenHandler(
            new ServiceTokenIssuer(Config(), "svc", Array.Empty<string>()), capture));

        await client.GetAsync("http://fabric.invalid/one");
        Assert.Equal("Bearer", capture.Last?.Scheme);
        Assert.False(string.IsNullOrEmpty(capture.Last?.Parameter));

        using var request = new HttpRequestMessage(HttpMethod.Get, "http://fabric.invalid/two");
        request.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", "caller-token");
        await client.SendAsync(request);
        Assert.Equal("caller-token", capture.Last?.Parameter);
    }

    private sealed class CaptureHandler : HttpMessageHandler
    {
        public System.Net.Http.Headers.AuthenticationHeaderValue? Last { get; private set; }

        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Last = request.Headers.Authorization;
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK));
        }
    }
}
