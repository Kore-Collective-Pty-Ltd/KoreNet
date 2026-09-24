using Xunit;
using LICK.KoreNet.Core.Interfaces;
using LICK.KoreNet.Core.Models;
using LICK.KoreNet.Core.Services;
using LICK.KoreNet.Infrastructure.KeyVault;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;

namespace LICK.KoreNet.UnitTests;

public class SigningServiceTests
{
    private readonly ILickSigningService _svc;
    private readonly IKeyVaultProvider _kvp;

    public SigningServiceTests()
    {
        var opts = Options.Create(new AzureKeyVaultOptions());
        _kvp = new AzureKeyVaultProvider(opts, NullLogger<AzureKeyVaultProvider>.Instance);
        _svc = new LickSigningService(_kvp, NullLogger<LickSigningService>.Instance);
    }

    [Fact]
    public async Task Sign_ReturnsValidSignature()
    {
        var result = await _svc.SignAsync(new SignRequest { Payload = "{\"test\": 1}" });
        Assert.NotEmpty(result.Signature);
        Assert.NotEmpty(result.KeyId);
        Assert.Equal("HMAC-SHA256", result.Algorithm);
    }

    [Fact]
    public async Task Verify_ValidSignature_ReturnsTrue()
    {
        var payload = "{\"test\": 1}";
        var signed = await _svc.SignAsync(new SignRequest { Payload = payload });
        var verified = await _svc.VerifyAsync(new VerifyRequest
        {
            Payload = payload,
            Signature = signed.Signature,
            KeyId = signed.KeyId
        });
        Assert.True(verified.IsValid);
        Assert.Equal("VALID", verified.Status);
    }

    [Fact]
    public async Task Verify_TamperedPayload_ReturnsFalse()
    {
        var signed = await _svc.SignAsync(new SignRequest { Payload = "{\"test\": 1}" });
        var verified = await _svc.VerifyAsync(new VerifyRequest
        {
            Payload = "{\"test\": 2}",
            Signature = signed.Signature,
            KeyId = signed.KeyId
        });
        Assert.False(verified.IsValid);
        Assert.Equal("INVALID", verified.Status);
    }

    [Fact]
    public async Task Verify_DeterministicAcrossKeyOrder()
    {
        var p1 = "{\"b\": 1, \"a\": 2}";
        var p2 = "{\"a\": 2, \"b\": 1}";
        var signed = await _svc.SignAsync(new SignRequest { Payload = p1 });
        var verified = await _svc.VerifyAsync(new VerifyRequest
        {
            Payload = p2,
            Signature = signed.Signature,
            KeyId = signed.KeyId
        });
        Assert.True(verified.IsValid);
    }

    [Fact]
    public async Task KeyRotate_CreatesNewKey()
    {
        var result = await _svc.RotateKeyAsync(new KeyRotateRequest());
        Assert.NotEmpty(result.NewKeyId);
        Assert.NotEqual(result.PreviousKeyId, result.NewKeyId);
    }

    [Fact]
    public async Task Sign_AfterRotation_UsesNewKey()
    {
        var before = await _svc.SignAsync(new SignRequest { Payload = "{\"x\": 1}" });
        await _svc.RotateKeyAsync(new KeyRotateRequest());
        var after = await _svc.SignAsync(new SignRequest { Payload = "{\"x\": 1}" });
        Assert.NotEqual(before.KeyId, after.KeyId);
    }
}
