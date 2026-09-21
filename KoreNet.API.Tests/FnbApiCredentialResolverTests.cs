using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// FNB's direct gateway previously required a bank-issued mutual-TLS certificate with
/// no alternative. These tests cover the trusted-topology (AP/ASN allowlist) fallback
/// added alongside the certificate path.
/// </summary>
public class FnbApiCredentialResolverTests
{
    private static IConfiguration ConfigWith(params (string key, string value)[] pairs) =>
        new ConfigurationBuilder().AddInMemoryCollection(
            pairs.Select(p => new KeyValuePair<string, string?>(p.key, p.value))).Build();

    [Fact]
    public void EnsureTransportSecurityConfigured_ThrowsWithNeitherCertNorTrustedTopology()
    {
        var config = ConfigWith();

        Assert.Throws<FnbTransportNotProvisionedException>(
            () => FnbApiCredentialResolver.EnsureTransportSecurityConfigured(config));
    }

    [Fact]
    public void EnsureTransportSecurityConfigured_PassesWhenRoutedViaSovereignStack()
    {
        var config = ConfigWith(("FnbApi:UseSovereignStack", "true"));

        FnbApiCredentialResolver.EnsureTransportSecurityConfigured(config);
    }

    [Fact]
    public void EnsureOAuthConfigured_ThrowsTransportNotProvisionedWhenCredentialsMissing()
    {
        var config = ConfigWith();

        Assert.Throws<FnbTransportNotProvisionedException>(
            () => FnbApiCredentialResolver.EnsureOAuthConfigured(config));
    }

    [Fact]
    public void EnsureTransportSecurityConfigured_PassesWithTrustedTopologyAndApNumber()
    {
        var config = ConfigWith(
            ("FnbApi:TrustedTopology", "true"),
            ("KoreNet:ApNumber", "AS65000"));

        FnbApiCredentialResolver.EnsureTransportSecurityConfigured(config);
    }

    [Fact]
    public void IsTrustedTopologyConfigured_RequiresBothFlagAndApNumber()
    {
        var flagOnly = ConfigWith(("FnbApi:TrustedTopology", "true"));
        var apOnly = ConfigWith(("KoreNet:ApNumber", "AS65000"));
        var both = ConfigWith(
            ("FnbApi:TrustedTopology", "true"),
            ("KoreNet:ApNumber", "AS65000"));

        Assert.False(FnbApiCredentialResolver.IsTrustedTopologyConfigured(flagOnly));
        Assert.False(FnbApiCredentialResolver.IsTrustedTopologyConfigured(apOnly));
        Assert.True(FnbApiCredentialResolver.IsTrustedTopologyConfigured(both));
    }

    // The FNB-CLIENT-* and fnb-qa-* Key Vault entries are byte-identical, so an operator
    // cannot tell from configuration alone which profile a call will use. Detection only —
    // see PointsAtIssuedGateway for why this is not a gate.
    [Fact]
    public void PointsAtIssuedGateway_IsTrueForTheShippedDefault()
    {
        Assert.True(FnbApiCredentialResolver.PointsAtIssuedGateway(ConfigWith()));
    }

    [Fact]
    public void PointsAtIssuedGateway_IsFalseWhenAnotherHostIsSupplied()
    {
        var config = ConfigWith(("FnbApi:BaseUrl", "https://api.fnb.co.za/apigateway"));

        Assert.False(FnbApiCredentialResolver.PointsAtIssuedGateway(config));
    }

    [Fact]
    public void PointsAtIssuedGateway_IsFalseOnTheSovereignEdgePath()
    {
        var config = ConfigWith(("FnbApi:UseSovereignStack", "true"));

        Assert.False(FnbApiCredentialResolver.PointsAtIssuedGateway(config));
    }

    [Fact]
    public void PointsAtIssuedGateway_IgnoresPathDifferencesOnTheSameHost()
    {
        var config = ConfigWith(("FnbApi:BaseUrl", $"https://{FnbApiCredentialResolver.IssuedGatewayHost}/something/else"));

        Assert.True(FnbApiCredentialResolver.PointsAtIssuedGateway(config));
    }

    [Fact]
    public void ResolveBaseUrl_StillDefaultsToTheGatewayFnbIssued()
    {
        Assert.Equal(
            FnbApiCredentialResolver.IssuedGatewayBaseUrl,
            FnbApiCredentialResolver.ResolveBaseUrl(ConfigWith()));
    }
}
