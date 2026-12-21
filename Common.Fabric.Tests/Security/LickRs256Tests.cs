using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Security;
using Xunit;

namespace Common.Fabric.Tests.Security;

// RS256 dual-verify primitive tests (HMAC->RS256 LICK migration, additive/behavior-neutral).
public class LickRs256Tests
{
    private const string Ts = "1716652800";

    private static byte[] SigningInput(string canonical, string ts)
        => Encoding.UTF8.GetBytes(canonical + "\n" + ts);

    [Fact]
    public void VerifyRs256_ValidSignature_ReturnsTrue()
    {
        using var rsa = RSA.Create(3072);
        var canonical = LickHmac.Canonicalize("{\"a\":1,\"b\":\"x\"}");
        var sig = rsa.SignData(SigningInput(canonical, Ts), HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        var b64 = Convert.ToBase64String(sig);

        Assert.True(LickHmac.VerifyRs256(canonical, Ts, b64, rsa));
        // hex-encoded form is also accepted
        Assert.True(LickHmac.VerifyRs256(canonical, Ts, Convert.ToHexString(sig), rsa));
    }

    [Fact]
    public void VerifyRs256_TamperedPayload_ReturnsFalse()
    {
        using var rsa = RSA.Create(3072);
        var canonical = LickHmac.Canonicalize("{\"a\":1}");
        var sig = Convert.ToBase64String(rsa.SignData(SigningInput(canonical, Ts), HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1));

        Assert.False(LickHmac.VerifyRs256(canonical, "1716652801", sig, rsa)); // different ts
        Assert.False(LickHmac.VerifyRs256("{\"a\":2}", Ts, sig, rsa));         // different body
    }

    [Fact]
    public void VerifyRs256_WrongKey_ReturnsFalse()
    {
        using var signer = RSA.Create(3072);
        using var other = RSA.Create(3072);
        var canonical = LickHmac.Canonicalize("{\"a\":1}");
        var sig = Convert.ToBase64String(signer.SignData(SigningInput(canonical, Ts), HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1));

        Assert.False(LickHmac.VerifyRs256(canonical, Ts, sig, other));
    }

    [Theory]
    [InlineData("")]
    [InlineData("not-base64-or-hex!!!")]
    public void VerifyRs256_MalformedOrEmptySignature_ReturnsFalse(string provided)
    {
        using var rsa = RSA.Create(3072);
        Assert.False(LickHmac.VerifyRs256("{}", Ts, provided, rsa));
    }

    [Fact]
    public void LoadRsaPublicKeyFromPem_RoundTrips_AndVerifies()
    {
        using var signer = RSA.Create(3072);
        var canonical = LickHmac.Canonicalize("{\"k\":\"v\"}");
        var sig = Convert.ToBase64String(signer.SignData(SigningInput(canonical, Ts), HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1));

        var pem = signer.ExportSubjectPublicKeyInfoPem();
        using var loaded = LickHmac.LoadRsaPublicKeyFromPem(pem);

        Assert.NotNull(loaded);
        Assert.True(LickHmac.VerifyRs256(canonical, Ts, sig, loaded!));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("-----BEGIN PUBLIC KEY-----\nnot-valid\n-----END PUBLIC KEY-----")]
    public void LoadRsaPublicKeyFromPem_InvalidOrEmpty_ReturnsNull(string? pem)
    {
        Assert.Null(LickHmac.LoadRsaPublicKeyFromPem(pem));
    }
}