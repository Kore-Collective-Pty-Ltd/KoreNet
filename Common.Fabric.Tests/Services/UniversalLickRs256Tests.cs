using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Services;

// Service-level RS256 dual-verify tests for UniversalLickService (S2b).
// All env-var mutation is confined to this single sequential test with try/finally
// restore, so it cannot race other tests that read the same process-global env vars.
public class UniversalLickRs256Tests
{
    private const string AcceptFlag = "LICK_ACCEPT_RS256";
    private const string PublicKeyPem = "LICK_RS256_PUBLIC_KEY_PEM";

    private static UniversalLickService BuildService()
    {
        var keyService = new Mock<ILickKeyService>();
        // Any stable key: the HMAC path must FAIL for an RS256-signed payload so the
        // RS256 fallback is exercised. This UTF8 key won't match the RSA signature.
        keyService
            .Setup(k => k.GetLickKeyAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(Convert.ToBase64String("hmac-key-that-will-not-match-rs256"u8.ToArray()));

        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);

        return new UniversalLickService(
            NullLogger<UniversalLickService>.Instance,
            keyService.Object,
            audit.Object,
            Mock.Of<IEncryptionService>());
    }

    [Fact]
    public async Task ValidateMultiSignature_AcceptsGeneratedSignatures_AndRejectsTamperedPayload()
    {
        var service = BuildService();
        var signatures = new System.Collections.Generic.List<Common.Fabric.Models.LickSignature>();
        const string payload = "{\"reportId\":\"test-report\"}";
        foreach (var signerId in new[] { "test-a", "test-b", "test-c" })
        {
            var generated = await service.GenerateLickSignatureAsync(payload, signerId);
            Assert.True(generated.Success);
            signatures.Add(new Common.Fabric.Models.LickSignature
            {
                Payload = payload,
                Signature = generated.Signature!,
                SignerId = signerId,
                Timestamp = generated.Timestamp
            });
        }

        var valid = await service.ValidateMultiSignatureAsync(signatures, 3);
        Assert.True(valid.IsValid);
        Assert.Equal(3, valid.ValidSignatures);

        signatures[0].Payload = "{\"reportId\":\"tampered\"}";
        var rejected = await service.ValidateMultiSignatureAsync(signatures, 3);
        Assert.False(rejected.IsValid);
        Assert.Equal(2, rejected.ValidSignatures);
    }

    [Fact]
    public async Task ValidateLickSignature_Rs256_FlagGated_And_HmacUnaffected()
    {
        var originalFlag = Environment.GetEnvironmentVariable(AcceptFlag);
        var originalPem = Environment.GetEnvironmentVariable(PublicKeyPem);
        try
        {
            const string payload = "{\"a\":1,\"b\":\"x\"}";
            var canonical = LickHmac.Canonicalize(payload);
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();

            using var signer = RSA.Create(3072);
            var input = Encoding.UTF8.GetBytes(canonical + "\n" + ts);
            var rs256Sig = Convert.ToBase64String(
                signer.SignData(input, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1));
            var pem = signer.ExportSubjectPublicKeyInfoPem();

            // (1) Flag OFF + key present => RS256 signature is NOT accepted (fail-closed default).
            Environment.SetEnvironmentVariable(AcceptFlag, null);
            Environment.SetEnvironmentVariable(PublicKeyPem, pem);
            var svc = BuildService();
            var off = await svc.ValidateLickSignatureAsync(payload, rs256Sig, "test-signer");
            Assert.False(off.IsValid);

            // (2) Flag ON + key present => RS256 signature accepted, reported as RS256.
            Environment.SetEnvironmentVariable(AcceptFlag, "true");
            var on = await svc.ValidateLickSignatureAsync(payload, rs256Sig, "test-signer");
            Assert.True(on.IsValid);
            Assert.Equal("RS256", on.ValidationMethod);

            // (3) Flag ON but no key configured => RS256 path unreachable, still fail-closed.
            Environment.SetEnvironmentVariable(PublicKeyPem, null);
            var noKey = await svc.ValidateLickSignatureAsync(payload, rs256Sig, "test-signer");
            Assert.False(noKey.IsValid);

            // (4) Flag ON => a genuine HMAC signature STILL validates as HMAC-SHA256 (no regression).
            Environment.SetEnvironmentVariable(PublicKeyPem, pem);
            var gen = await svc.GenerateLickSignatureAsync(payload, "test-signer");
            Assert.True(gen.Success);
            var hmac = await svc.ValidateLickSignatureAsync(payload, gen.Signature!, "test-signer");
            Assert.True(hmac.IsValid);
            Assert.Equal("HMAC-SHA256", hmac.ValidationMethod);
        }
        finally
        {
            Environment.SetEnvironmentVariable(AcceptFlag, originalFlag);
            Environment.SetEnvironmentVariable(PublicKeyPem, originalPem);
        }
    }
}
