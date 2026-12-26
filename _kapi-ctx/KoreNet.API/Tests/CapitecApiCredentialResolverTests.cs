using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

public class CapitecApiCredentialResolverTests
{
    private static IConfiguration Config(params (string Key, string Value)[] pairs) =>
        new ConfigurationBuilder()
            .AddInMemoryCollection(pairs.Select(p => new KeyValuePair<string, string?>(p.Key, p.Value)))
            .Build();

    [Fact]
    public void EnsureOAuthConfigured_FailsClosed_WhenNothingConfigured()
    {
        var ex = Assert.Throws<InvalidOperationException>(
            () => CapitecApiCredentialResolver.EnsureOAuthConfigured(Config(), CapitecRail.H2H));
        Assert.Contains("CAPITEC-H2H-CLIENT-ID", ex.Message);
    }

    [Fact]
    public void EnsureOAuthConfigured_FailsClosed_WhenSecretMissing()
    {
        var config = Config(
            ("CAPITEC-H2H-CLIENT-ID", "real-client-id"),
            ("CAPITEC-H2H-API-KEY", "real-api-key"));
        Assert.Throws<InvalidOperationException>(
            () => CapitecApiCredentialResolver.EnsureOAuthConfigured(config, CapitecRail.H2H));
    }

    [Fact]
    public void EnsureOAuthConfigured_RejectsPlaceholderPair_WhenIdEqualsSecret()
    {
        var config = Config(
            ("CAPITEC-H2H-CLIENT-ID", "same-value"),
            ("CAPITEC-H2H-CLIENT-SECRET", "same-value"),
            ("CAPITEC-H2H-API-KEY", "real-api-key"));

        var ex = Assert.Throws<InvalidOperationException>(
            () => CapitecApiCredentialResolver.EnsureOAuthConfigured(config, CapitecRail.H2H));
        Assert.Contains("placeholder", ex.Message, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void EnsureOAuthConfigured_Passes_WithDistinctIssuedCredentials()
    {
        var config = Config(
            ("CAPITEC-H2H-CLIENT-ID", "issued-client-id"),
            ("CAPITEC-H2H-CLIENT-SECRET", "issued-client-secret"),
            ("CAPITEC-H2H-API-KEY", "issued-api-key"));

        CapitecApiCredentialResolver.EnsureOAuthConfigured(config, CapitecRail.H2H);
    }

    [Fact]
    public void H2HRail_DoesNotFallBackToProductionCredentials()
    {
        var config = Config(
            ("CAPITEC-CLIENT-ID", "production-id"),
            ("CAPITEC-CLIENT-SECRET", "production-secret"),
            ("CAPITEC-API-KEY", "production-key"));

        Assert.Null(CapitecApiCredentialResolver.ResolveClientId(config, CapitecRail.H2H));
        Assert.Throws<InvalidOperationException>(
            () => CapitecApiCredentialResolver.EnsureOAuthConfigured(config, CapitecRail.H2H));
    }

    [Fact]
    public void EnsureTransportSecurityConfigured_FailsClosed_WhenNeitherCertNorTopology()
    {
        Assert.Throws<InvalidOperationException>(
            () => CapitecApiCredentialResolver.EnsureTransportSecurityConfigured(Config()));
    }

    [Fact]
    public void EnsureTransportSecurityConfigured_RejectsTrustedTopology_WithoutApNumber()
    {
        var config = Config(("CapitecApi:TrustedTopology", "true"));
        Assert.Throws<InvalidOperationException>(
            () => CapitecApiCredentialResolver.EnsureTransportSecurityConfigured(config));
    }

    [Fact]
    public void EnsureTransportSecurityConfigured_Passes_WithTrustedTopologyAndApNumber()
    {
        var config = Config(
            ("CapitecApi:TrustedTopology", "true"),
            ("KORENET_AP_NUMBER", "AS12345"));

        CapitecApiCredentialResolver.EnsureTransportSecurityConfigured(config);
    }

    [Fact]
    public void EnsureBaseUrlConfigured_FailsClosed_RatherThanAssumingAHost()
    {
        var ex = Assert.Throws<InvalidOperationException>(
            () => CapitecApiCredentialResolver.EnsureBaseUrlConfigured(Config(), CapitecRail.H2H));
        Assert.Contains("not configured", ex.Message);
    }

    [Fact]
    public void EnsureBaseUrlConfigured_RejectsNonHttps()
    {
        var config = Config(("CAPITEC-H2H-API-BASE-URL", "http://h2h.capitecbank.co.za"));
        Assert.Throws<InvalidOperationException>(
            () => CapitecApiCredentialResolver.EnsureBaseUrlConfigured(config, CapitecRail.H2H));
    }

    [Fact]
    public void EnsureBaseUrlConfigured_ReturnsConfiguredHttpsEndpoint()
    {
        var config = Config(("CAPITEC-H2H-API-BASE-URL", "https://h2h.capitecbank.co.za"));
        Assert.Equal(
            "https://h2h.capitecbank.co.za",
            CapitecApiCredentialResolver.EnsureBaseUrlConfigured(config, CapitecRail.H2H));
    }
}