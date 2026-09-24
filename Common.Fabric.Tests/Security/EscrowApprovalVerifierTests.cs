using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Security;
using Xunit;

namespace Common.Fabric.Tests.Security;

public sealed class EscrowApprovalVerifierTests
{
    private const string EscrowId = "ESC-2026-0001";
    private const string Action = "omega-escrow.release";
    private static readonly DateTimeOffset Now = DateTimeOffset.FromUnixTimeSeconds(1_790_000_000);

    private sealed class FixedTime : TimeProvider
    {
        public DateTimeOffset At { get; set; } = Now;
        public override DateTimeOffset GetUtcNow() => At;
    }

    private sealed record Signer(string Id, string KeyId, RSA Key);

    private static readonly Signer Lara = NewSigner("lara@korenet.cloud");
    private static readonly Signer Luke = NewSigner("luke@korenet.cloud");
    private static readonly Signer Outsider = NewSigner("mallory@example.test");

    private static Signer NewSigner(string id) =>
        new(id, $"https://vault.test/keys/escrow-signing-{id.Split('@')[0]}/0001", RSA.Create(3072));

    private static string RegistryJson(params Signer[] signers) => JsonSerializer.Serialize(new
    {
        version = 1,
        signers = signers.Select(s => new
        {
            signerId = s.Id,
            keyId = s.KeyId,
            publicKeyPem = s.Key.ExportSubjectPublicKeyInfoPem(),
            spkiSha256 = Convert.ToHexString(SHA256.HashData(s.Key.ExportSubjectPublicKeyInfo())).ToLowerInvariant(),
        }),
    });

    private static EscrowSignerApproval Sign(
        Signer signer,
        string escrowId = EscrowId,
        string action = Action,
        long? issuedAt = null,
        long lifetime = 240,
        string? nonce = null,
        string? keyId = null)
    {
        var issued = issuedAt ?? Now.ToUnixTimeSeconds();
        var unsigned = new EscrowSignerApproval
        {
            SignerId = signer.Id,
            KeyId = keyId ?? signer.KeyId,
            Action = action,
            Nonce = nonce ?? Convert.ToHexString(RandomNumberGenerator.GetBytes(16)),
            IssuedAtUnix = issued,
            ExpiresAtUnix = issued + lifetime,
        };
        var payload = Encoding.UTF8.GetBytes(EscrowApprovalVerifier.BuildCanonicalPayload(escrowId, unsigned));
        var signature = signer.Key.SignData(payload, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
        return new EscrowSignerApproval
        {
            SignerId = unsigned.SignerId,
            KeyId = unsigned.KeyId,
            Action = unsigned.Action,
            Nonce = unsigned.Nonce,
            IssuedAtUnix = unsigned.IssuedAtUnix,
            ExpiresAtUnix = unsigned.ExpiresAtUnix,
            Signature = Convert.ToBase64String(signature),
        };
    }

    private static EscrowApprovalVerifier Verifier(string? registryJson, FixedTime? time = null) =>
        new(() => registryJson is null ? null : EscrowSignerRegistry.Parse(registryJson),
            new InMemoryEscrowApprovalNonceStore(),
            time ?? new FixedTime());

    [Fact]
    public void TwoDistinctRegisteredSignersAreAuthorized()
    {
        var decision = Verifier(RegistryJson(Lara, Luke)).Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Luke) });

        Assert.True(decision.Authorized, string.Join("; ", decision.Rejections));
        Assert.Equal(new[] { Lara.Id, Luke.Id }, decision.VerifiedSigners.OrderBy(s => s));
    }

    [Fact]
    public void OneSignerTwiceIsNotTwoSigners()
    {
        var decision = Verifier(RegistryJson(Lara, Luke)).Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Lara) });

        Assert.False(decision.Authorized);
    }

    [Fact]
    public void UnregisteredSignerDoesNotCount()
    {
        var decision = Verifier(RegistryJson(Lara, Luke)).Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Outsider) });

        Assert.False(decision.Authorized);
        Assert.Contains(decision.Rejections, r => r.Contains("not in the escrow signer registry"));
    }

    [Fact]
    public void TypedNameWithForgedSignatureIsRejected()
    {
        var forged = Sign(Outsider);
        var impersonation = new EscrowSignerApproval
        {
            SignerId = Luke.Id,
            KeyId = Luke.KeyId,
            Action = Action,
            Nonce = forged.Nonce,
            IssuedAtUnix = forged.IssuedAtUnix,
            ExpiresAtUnix = forged.ExpiresAtUnix,
            Signature = forged.Signature,
        };

        var decision = Verifier(RegistryJson(Lara, Luke)).Verify(EscrowId, Action, new[] { Sign(Lara), impersonation });

        Assert.False(decision.Authorized);
        Assert.Contains(decision.Rejections, r => r.Contains("does not verify"));
    }

    [Theory]
    [InlineData("other-escrow", Action)]
    [InlineData(EscrowId, "omega-escrow.rollback")]
    public void SignatureIsBoundToEscrowAndAction(string signedEscrow, string signedAction)
    {
        var decision = Verifier(RegistryJson(Lara, Luke)).Verify(
            EscrowId, Action, new[] { Sign(Lara), Sign(Luke, escrowId: signedEscrow, action: signedAction) });

        Assert.False(decision.Authorized);
    }

    [Fact]
    public void ExpiredOverlongAndFutureApprovalsAreRejected()
    {
        var now = Now.ToUnixTimeSeconds();
        var verifier = Verifier(RegistryJson(Lara, Luke));

        Assert.False(verifier.Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Luke, issuedAt: now - 300, lifetime: 200) }).Authorized);
        Assert.False(verifier.Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Luke, lifetime: 301) }).Authorized);
        Assert.False(verifier.Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Luke, issuedAt: now + 31) }).Authorized);
        Assert.True(verifier.Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Luke, issuedAt: now + 30) }).Authorized);
    }

    [Fact]
    public void KeyIdMustMatchTheRegisteredKeyVersion()
    {
        var decision = Verifier(RegistryJson(Lara, Luke)).Verify(
            EscrowId, Action, new[] { Sign(Lara), Sign(Luke, keyId: Luke.KeyId + "-rotated") });

        Assert.False(decision.Authorized);
    }

    [Fact]
    public void ApprovalsCannotBeReplayed()
    {
        var verifier = Verifier(RegistryJson(Lara, Luke));
        var approvals = new[] { Sign(Lara), Sign(Luke) };

        Assert.True(verifier.Verify(EscrowId, Action, approvals).Authorized);
        var replay = verifier.Verify(EscrowId, Action, approvals);

        Assert.False(replay.Authorized);
        Assert.Contains(replay.Rejections, r => r.Contains("nonce was already used"));
    }

    [Fact]
    public void MissingOrInvalidRegistryAuthorizesNobody()
    {
        var approvals = new[] { Sign(Lara), Sign(Luke) };

        Assert.False(Verifier(null).Verify(EscrowId, Action, approvals).Authorized);

        var tampered = RegistryJson(Lara, Luke).Replace(
            Convert.ToHexString(SHA256.HashData(Luke.Key.ExportSubjectPublicKeyInfo())).ToLowerInvariant(),
            new string('0', 64));
        var decision = Verifier(tampered).Verify(EscrowId, Action, approvals);

        Assert.False(decision.Authorized);
        Assert.Contains(decision.Rejections, r => r.Contains("registry is invalid"));
    }

    [Fact]
    public void WeakKeysAreRefusedByTheRegistry()
    {
        var weak = new Signer("weak@korenet.cloud", "https://vault.test/keys/weak/1", RSA.Create(2048));

        Assert.Throws<InvalidDataException>(() => EscrowSignerRegistry.Parse(RegistryJson(Lara, weak)));
    }

    [Fact]
    public void CanonicalPayloadMatchesTheSigningScriptFormat()
    {
        var approval = new EscrowSignerApproval
        {
            SignerId = "lara@korenet.cloud",
            KeyId = "https://koreconfigsa.vault.azure.net/keys/escrow-signing-lara-lavi/abc",
            Action = Action,
            Nonce = "AAAABBBBCCCCDDDD",
            IssuedAtUnix = 1790000000,
            ExpiresAtUnix = 1790000240,
        };

        Assert.Equal(
            "korenet-escrow-approval/v1\n" +
            "escrowId=ESC-2026-0001\n" +
            "action=omega-escrow.release\n" +
            "signer=lara@korenet.cloud\n" +
            "keyId=https://koreconfigsa.vault.azure.net/keys/escrow-signing-lara-lavi/abc\n" +
            "nonce=AAAABBBBCCCCDDDD\n" +
            "issuedAt=1790000000\n" +
            "expiresAt=1790000240",
            EscrowApprovalVerifier.BuildCanonicalPayload(EscrowId, approval));
    }

    [Fact]
    public void RegistryFileFromEnvironmentIsHonoured()
    {
        var path = Path.GetTempFileName();
        var original = Environment.GetEnvironmentVariable(EscrowSignerRegistry.PathEnvVar);
        try
        {
            File.WriteAllText(path, RegistryJson(Lara, Luke));
            Environment.SetEnvironmentVariable(EscrowSignerRegistry.PathEnvVar, path);
            var verifier = EscrowApprovalVerifier.FromEnvironment(new InMemoryEscrowApprovalNonceStore(), new FixedTime());

            Assert.True(verifier.Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Luke) }).Authorized);

            Environment.SetEnvironmentVariable(EscrowSignerRegistry.PathEnvVar, null);
            Assert.False(verifier.Verify(EscrowId, Action, new[] { Sign(Lara), Sign(Luke) }).Authorized);
        }
        finally
        {
            Environment.SetEnvironmentVariable(EscrowSignerRegistry.PathEnvVar, original);
            File.Delete(path);
        }
    }
}
