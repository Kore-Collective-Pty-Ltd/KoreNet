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

    // The FNB-CLIENT-* and fnb-qa-* Key Vault entries are byte-identical, so a base URL left
    // on the QA gateway sends what an operator believes are production credentials to the
    // sandbox. Detection only — see PointsAtQaGateway for why this does not fail closed.
    [Fact]
    public void PointsAtQaGateway_IsTrueForTheShippedDefault()
    {
        Assert.True(FnbApiCredentialResolver.PointsAtQaGateway(ConfigWith()));
    }

    [Fact]
    public void PointsAtQaGateway_IsFalseWhenAProductionHostIsSupplied()
    {
        var config = ConfigWith(("FnbApi:BaseUrl", "https://api.fnb.co.za/apigateway"));

        Assert.False(FnbApiCredentialResolver.PointsAtQaGateway(config));
    }

    [Fact]
    public void PointsAtQaGateway_IsFalseOnTheSovereignEdgePath()
    {
        var config = ConfigWith(("FnbApi:UseSovereignStack", "true"));

        Assert.False(FnbApiCredentialResolver.PointsAtQaGateway(config));
    }

    [Fact]
    public void PointsAtQaGateway_IgnoresPathAndPortDifferencesOnTheSameHost()
    {
        var config = ConfigWith(("FnbApi:BaseUrl", $"https://{FnbApiCredentialResolver.QaGatewayHost}/something/else"));

        Assert.True(FnbApiCredentialResolver.PointsAtQaGateway(config));
    }

    [Fact]
    public void ResolveBaseUrl_StillDefaultsToTheOnlyGatewayFnbIssued()
    {
        Assert.Equal(
            FnbApiCredentialResolver.QaGatewayBaseUrl,
            FnbApiCredentialResolver.ResolveBaseUrl(ConfigWith()));
    }
}
