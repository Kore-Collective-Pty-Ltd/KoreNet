using System.Security.Cryptography;
using System.Text;
using KoreNet.API.Services.BankOnboarding;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class OnboardingSignatureAuthenticationTests
{
    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    public async Task MissingSigningKeyRejects(string? key)
    {
        Assert.False(await Service(key).ValidateSignatureAsync("{}", "anything", "123"));
    }

    [Theory]
    [InlineData("")]
    [InlineData("invalid")]
    [InlineData("zz00000000000000000000000000000000000000000000000000000000000000")]
    public async Task MalformedSignaturesReject(string signature)
    {
        Assert.False(await Service("test-only-key").ValidateSignatureAsync("{}", signature, "123"));
    }

    [Fact]
    public async Task ValidHexSignaturesAcceptButChangedPayloadOrTimestampRejects()
    {
        const string key = "test-only-key";
        var signature = Convert.ToHexString(HMACSHA256.HashData(Encoding.UTF8.GetBytes(key), Encoding.UTF8.GetBytes("{}\n123")));
        var service = Service(key);
        Assert.True(await service.ValidateSignatureAsync("{}", signature, "123"));
        Assert.True(await service.ValidateSignatureAsync("{}", signature.ToLowerInvariant(), "123"));
        Assert.False(await service.ValidateSignatureAsync("{ }", signature, "123"));
        Assert.False(await service.ValidateSignatureAsync("{}", signature, "124"));
    }

    private static OnboardingSecurityService Service(string? key) => new(
        NullLogger<OnboardingSecurityService>.Instance,
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Onboarding:SigningSecret"] = key
        }).Build(), Mock.Of<IDistributedCache>());
}