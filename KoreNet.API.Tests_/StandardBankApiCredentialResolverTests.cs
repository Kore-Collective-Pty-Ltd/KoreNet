using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// The H2H rail previously fell back to a hardcoded KoreNet-internal hostname
/// (H2HDefault) when unconfigured, so a missing bank-supplied endpoint was silently
/// swapped for a fake one instead of failing. These tests exist because that fallback
/// was removed in favour of fail-closed configuration.
/// </summary>
public class StandardBankApiCredentialResolverTests
{
    private static IConfiguration ConfigWith(params (string key, string value)[] pairs) =>
        new ConfigurationBuilder().AddInMemoryCollection(
            pairs.Select(p => new KeyValuePair<string, string?>(p.key, p.value))).Build();

    [Fact]
    public void ResolveBaseUrl_H2H_ThrowsWhenUnconfigured_InsteadOfSilentlyDefaulting()
    {
        var config = ConfigWith();

        var error = Assert.Throws<InvalidOperationException>(
            () => StandardBankApiCredentialResolver.ResolveBaseUrl(config, StandardBankRail.H2H));

        Assert.Contains("STANDARD-BANK-H2H-API-BASE-URL", error.Message);
    }

    [Fact]
    public void ResolveBaseUrl_H2H_ReturnsConfiguredHttpsEndpoint()
    {
        var config = ConfigWith(("StandardBankApi:H2H:BaseUrl", "https://bank-supplied.standardbank.example/"));

        var resolved = StandardBankApiCredentialResolver.ResolveBaseUrl(config, StandardBankRail.H2H);

        Assert.Equal("https://bank-supplied.standardbank.example/", resolved);
    }

    [Fact]
    public void ResolveBaseUrl_H2H_RejectsNonHttpsEndpoint()
    {
        var config = ConfigWith(("StandardBankApi:H2H:BaseUrl", "http://not-encrypted.example/"));

        Assert.Throws<InvalidOperationException>(
            () => StandardBankApiCredentialResolver.ResolveBaseUrl(config, StandardBankRail.H2H));
    }

    [Fact]
    public void EnsureTransportSecurityConfigured_H2H_ThrowsWithNeitherCertNorTrustedTopology()
    {
        var config = ConfigWith();

        Assert.Throws<InvalidOperationException>(
            () => StandardBankApiCredentialResolver.EnsureTransportSecurityConfigured(config, StandardBankRail.H2H));
    }

    [Fact]
    public void EnsureTransportSecurityConfigured_H2H_PassesWithTrustedTopologyAndApNumber()
    {
        var config = ConfigWith(
            ("StandardBankApi:TrustedTopology", "true"),
            ("KoreNet:ApNumber", "AS65000"));

        StandardBankApiCredentialResolver.EnsureTransportSecurityConfigured(config, StandardBankRail.H2H);
    }

    [Fact]
    public void IsTrustedTopologyConfigured_RequiresBothFlagAndApNumber()
    {
        var flagOnly = ConfigWith(("StandardBankApi:TrustedTopology", "true"));
        var apOnly = ConfigWith(("KoreNet:ApNumber", "AS65000"));
        var both = ConfigWith(
            ("StandardBankApi:TrustedTopology", "true"),
            ("KoreNet:ApNumber", "AS65000"));

        Assert.False(StandardBankApiCredentialResolver.IsTrustedTopologyConfigured(flagOnly));
        Assert.False(StandardBankApiCredentialResolver.IsTrustedTopologyConfigured(apOnly));
        Assert.True(StandardBankApiCredentialResolver.IsTrustedTopologyConfigured(both));
    }
}
