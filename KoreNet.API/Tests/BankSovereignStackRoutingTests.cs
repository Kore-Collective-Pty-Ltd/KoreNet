using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Guards the config precedence that keeps bank traffic off the sovereign edge hosts.
/// fnb.edge.korenet.cloud and standardbank.edge.korenet.cloud have no ingress rule and no
/// certificate, so a per-bank opt-out must outrank the fleet-wide
/// FOURONE7_REQUIRE_SOVEREIGN_STACK flag. Collapsing these back into a flat OR chain silently
/// routes live payment traffic at a host that does not exist.
/// </summary>
public class BankSovereignStackRoutingTests
{
    private static IConfiguration Config(params (string Key, string Value)[] pairs)
    {
        var values = new Dictionary<string, string?>();
        foreach (var (key, value) in pairs)
        {
            values[key] = value;
        }

        return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
    }

    [Theory]
    [InlineData("false")]
    [InlineData("0")]
    [InlineData("no")]
    public void Fnb_per_bank_opt_out_beats_fleet_wide_flag(string optOut)
    {
        var config = Config(
            ("FnbApi:UseSovereignStack", optOut),
            ("FOURONE7_REQUIRE_SOVEREIGN_STACK", "1"));

        Assert.False(FnbApiCredentialResolver.RequiresSovereignStackPath(config));
            Assert.Equal("https://api.p.fnb.co.za/apigateway", FnbApiCredentialResolver.ResolveBaseUrl(config));
    }

    [Fact]
    public void Fnb_per_bank_opt_in_still_selects_the_edge()
    {
        var config = Config(("FnbApi:UseSovereignStack", "true"));

        Assert.True(FnbApiCredentialResolver.RequiresSovereignStackPath(config));
    }

    [Fact]
    public void Fnb_falls_back_to_fleet_wide_flag_when_unset()
    {
        var config = Config(("FOURONE7_REQUIRE_SOVEREIGN_STACK", "1"));

        Assert.True(FnbApiCredentialResolver.RequiresSovereignStackPath(config));
    }

    [Theory]
    [InlineData("false")]
    [InlineData("0")]
    [InlineData("no")]
    public void StandardBank_per_bank_opt_out_beats_fleet_wide_flag(string optOut)
    {
        var config = Config(
            ("StandardBankApi:UseSovereignStack", optOut),
            ("FOURONE7_REQUIRE_SOVEREIGN_STACK", "1"));

        Assert.False(StandardBankApiCredentialResolver.RequiresSovereignStackPath(config));
    }

    [Fact]
    public void StandardBank_falls_back_to_fleet_wide_flag_when_unset()
    {
        var config = Config(("FOURONE7_REQUIRE_SOVEREIGN_STACK", "1"));

        Assert.True(StandardBankApiCredentialResolver.RequiresSovereignStackPath(config));
    }

    /// <summary>
    /// The edge path exempts the mutual-TLS guard because it is meant to terminate inside
    /// KoreNet. Off the edge, a missing bank-issued certificate must fail closed rather than
    /// attempt an unauthenticated call to the real gateway.
    /// </summary>
    [Fact]
    public void Fnb_direct_path_without_certificate_or_trusted_topology_fails_closed()
    {
        var config = Config(
            ("FnbApi:UseSovereignStack", "false"),
            ("FOURONE7_REQUIRE_SOVEREIGN_STACK", "1"));

        var ex = Assert.Throws<FnbTransportNotProvisionedException>(
            () => FnbApiCredentialResolver.EnsureTransportSecurityConfigured(config));

        Assert.Contains("FNB-TRANSPORT-CERT-PFX", ex.Message);
    }

    [Fact]
    public void Fnb_trusted_topology_without_ap_number_fails_closed()
    {
        var config = Config(
            ("FnbApi:UseSovereignStack", "false"),
            ("FnbApi:TrustedTopology", "true"));

        Assert.False(FnbApiCredentialResolver.IsTrustedTopologyConfigured(config));
        Assert.Throws<FnbTransportNotProvisionedException>(
            () => FnbApiCredentialResolver.EnsureTransportSecurityConfigured(config));
    }

    [Fact]
    public void Fnb_trusted_topology_with_ap_number_admits_certificateless_path()
    {
        var config = Config(
            ("FnbApi:UseSovereignStack", "false"),
            ("FnbApi:TrustedTopology", "true"),
            ("KORENET_AP_NUMBER", "TEST-ASN-FNB"));

        Assert.True(FnbApiCredentialResolver.IsTrustedTopologyConfigured(config));
        FnbApiCredentialResolver.EnsureTransportSecurityConfigured(config);
    }

    [Fact]
    public void Fnb_trusted_topology_does_not_lift_oauth_requirement()
    {
        var config = Config(
            ("FnbApi:UseSovereignStack", "false"),
            ("FnbApi:TrustedTopology", "true"),
            ("KORENET_AP_NUMBER", "TEST-ASN-FNB"));

        Assert.Throws<FnbTransportNotProvisionedException>(
            () => FnbApiCredentialResolver.EnsureOAuthConfigured(config));
    }

    private static (string Key, string Value)[] StandardBankDirectPath =>
    [
        ("StandardBankApi:UseSovereignStack", "false"),
        ("FOURONE7_REQUIRE_SOVEREIGN_STACK", "0"),
    ];

    [Fact]
    public void StandardBank_direct_path_without_certificate_or_trusted_topology_fails_closed()
    {
        var ex = Assert.Throws<InvalidOperationException>(
            () => StandardBankApiCredentialResolver.EnsureTransportSecurityConfigured(
                Config(StandardBankDirectPath)));

        Assert.Contains("STANDARDBANK-TRANSPORT-CERT-PFX", ex.Message);
    }

    [Fact]
    public void StandardBank_trusted_topology_without_ap_number_fails_closed()
    {
        var config = Config([
            .. StandardBankDirectPath,
            ("StandardBankApi:TrustedTopology", "true"),
        ]);

        Assert.False(StandardBankApiCredentialResolver.IsTrustedTopologyConfigured(config));
        Assert.Throws<InvalidOperationException>(
            () => StandardBankApiCredentialResolver.EnsureTransportSecurityConfigured(config));
    }

    [Fact]
    public void StandardBank_trusted_topology_with_ap_number_admits_certificateless_path()
    {
        var config = Config([
            .. StandardBankDirectPath,
            ("StandardBankApi:TrustedTopology", "true"),
            ("KORENET_AP_NUMBER", "TEST-ASN-SB"),
        ]);

        Assert.True(StandardBankApiCredentialResolver.IsTrustedTopologyConfigured(config));
        StandardBankApiCredentialResolver.EnsureTransportSecurityConfigured(config);
    }
}
