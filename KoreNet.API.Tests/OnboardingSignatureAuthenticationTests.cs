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

    [Fact]
    public void CanonicalizeForSigningExcisesSignatureAndPreservesDocumentOrder()
    {
        const string raw = "{\"applicationId\":\"BANK-ONBOARD-DEUTDEFF\",\"bankName\":\"Deutsche Bank\",\"signature\":\"deadbeef\",\"timestamp\":1734556800}";
        Assert.Equal(
            "{\"applicationId\":\"BANK-ONBOARD-DEUTDEFF\",\"bankName\":\"Deutsche Bank\",\"timestamp\":1734556800}",
            OnboardingSecurityService.CanonicalizeForSigning(raw));
    }

    [Fact]
    public void CanonicalizeForSigningCompactsWhitespaceLikeThePythonSigner()
    {
        // The off-platform Python signer canonicalizes with compact separators in
        // document order; the server must reproduce byte-identical output regardless
        // of how the wire JSON was spaced.
        const string spaced = "{ \"a\" : 1, \"nested\" : { \"x\" : true }, \"signature\" : \"aa\" }";
        Assert.Equal(
            "{\"a\":1,\"nested\":{\"x\":true}}",
            OnboardingSecurityService.CanonicalizeForSigning(spaced));
    }

    [Fact]
    public async Task EndToEndCanonicalContractMatchesOffPlatformSigner()
    {
        // Pins the exact contract the Python korenet_lick_client implements:
        // hex HMAC-SHA256 over canonicalize(body-without-signature) + "\n" + timestamp,
        // key = utf8 of the plaintext secret.
        const string key = "test-only-key-not-base64!";
        const string canonical = "{\"applicationId\":\"X\",\"timestamp\":1734556800}";
        var signature = Convert.ToHexString(
            HMACSHA256.HashData(Encoding.UTF8.GetBytes(key), Encoding.UTF8.GetBytes(canonical + "\n1734556800")))
            .ToLowerInvariant();
        var service = Service(key);
        Assert.True(await service.ValidateSignatureAsync(canonical, signature, "1734556800"));
    }

    [Fact]
    public void Base64KeyMaterialDecodesLikeThePythonSigner()
    {
        // Python: base64-decode when valid, utf8 otherwise. The server must match or
        // every signature rejects even with correct canonicalization.
        var raw = Encoding.UTF8.GetBytes("0123456789abcdef");
        var b64 = Convert.ToBase64String(raw);
        Assert.Equal(raw, OnboardingSecurityService.DecodeKeyMaterial(b64));
        Assert.Equal(Encoding.UTF8.GetBytes("not-valid-base64!"), OnboardingSecurityService.DecodeKeyMaterial("not-valid-base64!"));
    }

    [Fact]
    public async Task UnifiedServiceRejectsEmptySignatureAndValidatesHexFixedTime()
    {
        // The unified onboarding orchestration service previously accepted empty
        // signatures outright and compared base64 non-fixed-time. It must now share
        // the hex / fixed-time / fail-closed contract.
        const string key = "test-only-key-not-base64!";
        var service = UnifiedService(key);
        Assert.False(await service.ValidateSignatureAsync("{}", "", "123"));
        Assert.False(await service.ValidateSignatureAsync("{}", "nothex", "123"));
        var signature = Convert.ToHexString(
            HMACSHA256.HashData(Encoding.UTF8.GetBytes(key), Encoding.UTF8.GetBytes("{}\n123")))
            .ToLowerInvariant();
        Assert.True(await service.ValidateSignatureAsync("{}", signature, "123"));
        Assert.False(await service.ValidateSignatureAsync("{ }", signature, "123"));
        Assert.False(await service.ValidateSignatureAsync("{}", signature, "124"));
    }

    private static OnboardingSecurityService Service(string? key) => new(
        NullLogger<OnboardingSecurityService>.Instance,
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Onboarding:SigningSecret"] = key
        }).Build(), Mock.Of<IDistributedCache>());

    private static KoreNet.API.Onboarding.Services.OnboardingOrchestrationSecurityService UnifiedService(string? key) => new(
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Onboarding:HmacSecret"] = key
        }).Build(), Mock.Of<IDistributedCache>());
}