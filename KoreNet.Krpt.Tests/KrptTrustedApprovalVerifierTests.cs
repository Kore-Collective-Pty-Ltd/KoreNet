using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Common.Krpt;
using Xunit;

namespace KoreNet.Krpt.Tests;

public sealed class KrptTrustedApprovalVerifierTests
{
    [Fact]
    public void Real_runbook_signature_verifies_without_reserializing_timestamps()
    {
        using var rsa = RSA.Create(2048);
        var verifier = Signed(rsa);
        Assert.True(verifier.Verify(verifier.Envelope, Authority(rsa)));
        Assert.Equal("KRPT.TEST.APPROVAL", verifier.Envelope.TriggerId);
    }

    [Fact]
    public void Different_key_or_changed_projected_context_is_refused()
    {
        using var rsa = RSA.Create(2048);
        using var other = RSA.Create(2048);
        var verifier = Signed(rsa);
        Assert.False(verifier.Verify(verifier.Envelope, Authority(other)));
        Assert.False(verifier.Verify(verifier.Envelope with { TriggerId = "other" }, Authority(rsa)));
        Assert.False(verifier.Verify(verifier.Envelope with { CorrelationId = "other" }, Authority(rsa)));
        Assert.False(verifier.Verify(verifier.Envelope with { ParametersSha256 = new string('a', 64) }, Authority(rsa)));
    }

    internal static KrptTrustedAuthority Authority(RSA rsa) => new()
    {
        AuthorityId = "test-authority", Enabled = true, Roles = ["reviewer"],
        SourceChannels = ["test-channel"], Algorithms = ["RS256"], PublicKeyPem = rsa.ExportSubjectPublicKeyInfoPem(),
    };

    internal static KrptRunbookApprovalVerifier Signed(RSA rsa)
    {
        var unsigned = "{\"algorithm\":\"RS256\",\"authorityId\":\"test-authority\",\"authorityRole\":\"reviewer\",\"correlationId\":\"11111111-1111-4111-8111-111111111111\",\"expiresAt\":\"2026-09-14T10:04:00.000Z\",\"issuedAt\":\"2026-09-14T10:00:00.000Z\",\"nonce\":\"test_nonce_0123456789\",\"parametersSha256\":\"44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a\",\"runbookId\":\"KRPT.TEST.APPROVAL\",\"sourceChannel\":\"test-channel\",\"version\":1}";
        var signature = Convert.ToBase64String(rsa.SignData(Encoding.UTF8.GetBytes(unsigned), HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1));
        var fields = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(unsigned)!;
        fields.Add("signature", JsonSerializer.SerializeToElement(signature));
        return new KrptRunbookApprovalVerifier(JsonSerializer.Serialize(fields));
    }
}