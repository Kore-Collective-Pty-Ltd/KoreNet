using CardManagementPortal.Module.Services;
using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class SecretSettingPolicyTests
{
    [Theory]
    [InlineData("kcm1-kcm2-url", "KCM1")]
    [InlineData("kcm2-koreledger-api-url", "KCM2")]
    [InlineData("tier-one-market-data-url", "TRADING1")]
    [InlineData("trading2-koretradex-api-url", "TRADING2")]
    public void ResolveScope_AcceptsOnlyFourPrefixes(string name, string expectedScope)
    {
        Assert.True(SecretSettingPolicy.IsAllowedName(name));
        Assert.Equal(expectedScope, SecretSettingPolicy.ResolveScope(name));
    }

    [Theory]
    [InlineData("azure-client-secret")]
    [InlineData("payments-api-key")]
    [InlineData("kcm3-node-url")]
    [InlineData("KCM1-UPPERCASE")]
    public void IsAllowedName_RejectsUnrelatedAliases(string name)
    {
        Assert.False(SecretSettingPolicy.IsAllowedName(name));
    }

    [Fact]
    public void AllowedAliases_ContainsOnlyTheFourApprovedScopes()
    {
        Assert.Equal(53, SecretSettingPolicy.AllowedAliases.Count);
        Assert.All(
            SecretSettingPolicy.AllowedAliases,
            alias => Assert.Contains(
                SecretSettingPolicy.ResolveScope(alias),
                new[] { "KCM1", "KCM2", "TRADING1", "TRADING2" }));
    }

    [Fact]
    public void ValidateUrl_AllowsHttpsAndInternalServiceUrls()
    {
        Assert.Equal(
            "https://kcm2.korenet.cloud",
            SecretSettingPolicy.ValidateUrl("https://kcm2.korenet.cloud/"));
        Assert.Equal(
            "http://koretradex-platform.default.svc.cluster.local",
            SecretSettingPolicy.ValidateUrl("http://koretradex-platform.default.svc.cluster.local"));
    }

    [Theory]
    [InlineData("http://external.example")]
    [InlineData("https://external.example")]
    [InlineData("https://169.254.169.254")]
    [InlineData("https://user:password@example.com")]
    [InlineData("https://example.com/#fragment")]
    [InlineData("not-a-url")]
    public void ValidateUrl_RejectsUnsafeValues(string value)
    {
        Assert.Throws<ArgumentException>(() => SecretSettingPolicy.ValidateUrl(value));
    }
}