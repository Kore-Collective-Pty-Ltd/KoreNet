using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using KoreOps.PNR.Module.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Org.BouncyCastle.Crypto.Generators;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Crypto.Signers;
using Org.BouncyCastle.Security;
using Xunit;

namespace KoreOps.PNR.Module.Tests;

/// <summary>
/// G-P1-005 cover: the shadow attestation validator must accept ONLY a real,
/// signed, fresh SHADOW_RUN_EVIDENCE artifact measured by the rehearsal
/// harness — never static configuration — and the drill bypass must itself
/// be quorum-gated.
/// </summary>
public class PnrShadowAttestationValidatorTests : IDisposable
{
    private static readonly byte[] TestKey = SHA256.HashData(
        Encoding.UTF8.GetBytes("pnr-shadow-test-key-material"));
    private static readonly string TestKeyB64 = Convert.ToBase64String(TestKey);

    private readonly string _dir = Path.Combine(
        Path.GetTempPath(), "pnr-shadow-tests-" + Guid.NewGuid().ToString("N"));

    public PnrShadowAttestationValidatorTests() => Directory.CreateDirectory(_dir);
    public void Dispose()
    {
        try { Directory.Delete(_dir, recursive: true); } catch { }
    }

    private PnrShadowAttestationValidator Validator(IDictionary<string, string?> settings)
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(settings)
            .Build();
        return new PnrShadowAttestationValidator(
            config, NullLogger<PnrShadowAttestationValidator>.Instance);
    }

    private static IDictionary<string, string?> BaseSettings(string dir) =>
        new Dictionary<string, string?>
        {
            ["PnrControlPlane:ShadowAttestation:EvidenceDirectory"] = dir,
            ["PnrControlPlane:ShadowAttestation:EvidenceHmacKey"] = TestKeyB64,
        };

    // ------------------------------------------------------------------
    // Artifact builder — produces exactly what the Python harness emits.
    // ------------------------------------------------------------------

    private string WriteEvidence(
        string fileName = "SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20260101T000000Z.json",
        string runUtc = "2999-01-01T00:00:00Z",
        int? teamsVisibility = 100,
        int? crmAnchoring = 100,
        int? silentApprovals = 0,
        int? unapprovedPayments = 0,
        int? unverifiedReleases = 0,
        bool sign = true,
        bool includeHash = true,
        string? stepStatus = "PASS",
        bool? allStepsPassed = true,
        bool? tamperAfterSign = null)
    {
        var steps = new JsonArray(
            new JsonObject { ["id"] = "corridor-shadow-run", ["status"] = stepStatus ?? "PASS" },
            new JsonObject { ["id"] = "pnr-preflight", ["status"] = "SHADOW" });

        var artifact = new JsonObject
        {
            ["schema"] = "korenet.shadow_run_evidence/v1",
            ["runbookId"] = "RB-MASTER-SOVEREIGN-ARMED-V1",
            ["mode"] = "SHADOW_ONLY",
            ["shadowMode"] = true,
            ["executeMode"] = false,
            ["armed"] = false,
            ["armPerformed"] = false,
            ["failClosed"] = true,
            ["movesMoney"] = false,
            ["setsCustomerVisible"] = false,
            ["writesSuppressed"] = true,
            ["externalDispatches"] = 0,
            ["correlationId"] = "CORR-TEST-0001",
            ["runUtc"] = runUtc,
            ["harness"] = new JsonObject { ["name"] = "tests/run_rb_master_sovereign_armed_shadow.py" },
            ["steps"] = steps,
            ["result"] = new JsonObject
            {
                ["allStepsPassed"] = allStepsPassed,
                ["paymentsAccepted"] = 3,
                ["payments"] = new JsonArray(),
                ["deniedProbe"] = new JsonObject { ["accepted"] = false },
            },
            ["eventBus"] = new JsonObject
            {
                ["korenet-ops-events"] = new JsonArray(),
                ["korenet-settlement-events"] = new JsonArray(),
            },
            ["settlementJournal"] = new JsonObject
            {
                ["path"] = "x", ["ledgerCommits"] = 3, ["outcomes"] = 3, ["factRecords"] = 9,
            },
            ["metrics"] = new JsonObject
            {
                ["teamsVisibilityPercent"] = teamsVisibility,
                ["crmAnchoringPercent"] = crmAnchoring,
                ["silentApprovals"] = silentApprovals,
                ["unapprovedPayments"] = unapprovedPayments,
                ["unverifiedReleases"] = unverifiedReleases,
            },
            ["metricsMethod"] = new JsonObject(),
            ["safety"] = new JsonObject { ["approvedForArmedExecution"] = "NO" },
        };

        string CanonicalOf(JsonObject node)
        {
            var json = node.ToJsonString();
            using var doc = JsonDocument.Parse(json);
            return PnrCanonicalJson.Write(doc.RootElement);
        }

        if (includeHash)
        {
            var body = (JsonObject)JsonNode.Parse(artifact.ToJsonString())!;
            body.Remove("evidenceHash");
            foreach (var f in new[] { "lickTimestamp", "lickKeyId", "lickAlgorithm", "lickSignature" })
                body.Remove(f);
            var hash = Convert.ToHexString(
                SHA256.HashData(Encoding.UTF8.GetBytes(CanonicalOf(body))))
                .ToLowerInvariant();
            artifact["evidenceHash"] = hash;
        }

        if (sign)
        {
            var signed = (JsonObject)JsonNode.Parse(artifact.ToJsonString())!;
            foreach (var f in new[] { "lickTimestamp", "lickKeyId", "lickAlgorithm", "lickSignature" })
                signed.Remove(f);
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var canonical = CanonicalOf(signed);
            var sig = HmacHex(TestKey, canonical, ts);
            artifact["lickTimestamp"] = ts;
            artifact["lickKeyId"] = "test-key";
            artifact["lickAlgorithm"] = "HMAC-SHA256";
            artifact["lickSignature"] = sig;
        }

        var path = Path.Combine(_dir, fileName);
        File.WriteAllText(path, artifact.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));

        if (tamperAfterSign is true)
        {
            // Flip a measured metric post-signing — must break hash+signature.
            var tampered = JsonNode.Parse(File.ReadAllText(path))!.AsObject();
            tampered["metrics"]!["teamsVisibilityPercent"] = 1;
            File.WriteAllText(path, tampered.ToJsonString());
        }
        return path;
    }

    private static string HmacHex(byte[] key, string canonical, long unixTs)
    {
        var data = Encoding.UTF8.GetBytes(canonical + "\n" + unixTs);
        using var h = new HMACSHA256(key);
        return Convert.ToHexString(h.ComputeHash(data)).ToLowerInvariant();
    }

    // ------------------------------------------------------------------
    // Canonical JSON parity with Python json.dumps(sort_keys, compact, ascii)
    // ------------------------------------------------------------------

    [Fact]
    public void CanonicalJson_MatchesPythonDumps()
    {
        const string json = """
        {"b":1,"a":"x<y&z'\u00e9\ud83d\ude00","c":[true,null,"tab\there"],"d":{"z":2,"a":1}}
        """;
        using var doc = JsonDocument.Parse(json);
        var canonical = PnrCanonicalJson.Write(doc.RootElement);
        // Python: json.dumps(obj, sort_keys=True, separators=(",",":"), ensure_ascii=True)
        // -> é becomes é, 😀 becomes a UTF-16 surrogate pair, and
        //    <, >, &, ' are NOT escaped.
        Assert.Equal(
            "{\"a\":\"x<y&z'\\u00e9\\ud83d\\ude00\",\"b\":1,\"c\":[true,null,\"tab\\there\"],\"d\":{\"a\":1,\"z\":2}}",
            canonical);
    }

    // ------------------------------------------------------------------
    // Evidence acceptance / rejection
    // ------------------------------------------------------------------

    [Fact]
    public async Task ValidSignedFreshEvidence_IsAccepted()
    {
        WriteEvidence();
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.True(result.IsValid, string.Join("; ", result.Failures));
        Assert.False(result.DrillBypassApproved);
        Assert.NotNull(result.EvidenceArtifactPath);
        Assert.Equal("2999-01-01T00:00:00Z", result.EvidenceRunUtc);
    }

    [Fact]
    public async Task NoEvidenceArtifact_IsRejected()
    {
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.Contains(result.Failures, f => f.Contains("no SHADOW_RUN_EVIDENCE"));
    }

    [Fact]
    public async Task MissingEvidenceDirectory_IsRejected()
    {
        var settings = BaseSettings(_dir);
        settings["PnrControlPlane:ShadowAttestation:EvidenceDirectory"] =
            Path.Combine(_dir, "does-not-exist");
        var v = Validator(settings);
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.Contains(result.Failures, f => f.Contains("does not exist"));
    }

    [Fact]
    public async Task TamperedArtifact_IsRejected()
    {
        WriteEvidence(tamperAfterSign: true);
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.Contains(result.Failures,
            f => f.Contains("evidenceHash mismatch") || f.Contains("LICK signature"));
    }

    [Fact]
    public async Task UnsignedArtifact_IsRejected()
    {
        WriteEvidence(sign: false);
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.Contains(result.Failures, f => f.Contains("no LICK signature"));
    }

    [Fact]
    public async Task StaleEvidence_IsRejected()
    {
        // 60 days old, default max age 30.
        WriteEvidence(runUtc: DateTimeOffset.UtcNow.AddDays(-60).ToString("O"));
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.Contains(result.Failures, f => f.Contains("stale"));
    }

    [Fact]
    public async Task FailedStep_IsRejected()
    {
        WriteEvidence(stepStatus: "FAIL");
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.Contains(result.Failures, f => f.Contains("did not pass"));
    }

    [Fact]
    public async Task LowMeasuredMetric_IsRejected()
    {
        WriteEvidence(teamsVisibility: 40);
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.Contains(result.Failures, f => f.Contains("teamsVisibilityPercent"));
    }

    [Fact]
    public async Task NonZeroUnapprovedPayments_IsRejected()
    {
        WriteEvidence(unapprovedPayments: 2);
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.Contains(result.Failures, f => f.Contains("unapprovedPayments"));
    }

    [Fact]
    public async Task ArmedFlagInEvidence_IsRejected()
    {
        WriteEvidence();
        var path = Directory.GetFiles(_dir, "SHADOW_RUN_EVIDENCE_*.json").Single();
        var doc = JsonNode.Parse(File.ReadAllText(path))!.AsObject();
        doc["armed"] = true; // flip post-sign — also caught by hash/sig, but flag check fires too
        // Re-sign so ONLY the flag check can fail? No — flipping invalidates
        // signature; both failures are acceptable. Assert invalid either way.
        File.WriteAllText(path, doc.ToJsonString());
        var v = Validator(BaseSettings(_dir));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
    }

    // ------------------------------------------------------------------
    // Quorum-gated drill bypass
    // ------------------------------------------------------------------

    private string WriteQuorumArtifact(bool corruptSignature = false)
    {
        var keyGen = new Ed25519KeyPairGenerator();
        keyGen.Init(new Ed25519KeyGenerationParameters(new SecureRandom()));
        var signers = new List<(string id, Ed25519PrivateKeyParameters priv,
            Ed25519PublicKeyParameters pub)>();
        for (var i = 1; i <= 3; i++)
        {
            var kp = keyGen.GenerateKeyPair();
            signers.Add(($"signer-{i}",
                (Ed25519PrivateKeyParameters)kp.Private,
                (Ed25519PublicKeyParameters)kp.Public));
        }

        var canonicalPayload = PnrCanonicalJson.Write(JsonDocument.Parse(
            """{"requestedAction":"ARM_MASTER_SOVEREIGN_FULL_STACK_V1","runbookId":"RB-MASTER-SOVEREIGN-ARMED-V1"}""").RootElement);
        var message = Encoding.UTF8.GetBytes(canonicalPayload);

        var signatures = new JsonArray();
        foreach (var (id, priv, _) in signers)
        {
            var signer = new Ed25519Signer();
            signer.Init(true, priv);
            signer.BlockUpdate(message, 0, message.Length);
            var sig = signer.GenerateSignature();
            if (corruptSignature && id == "signer-1")
                sig[0] ^= 0xFF;
            signatures.Add(new JsonObject
            {
                ["signerId"] = id,
                ["signatureB64"] = Convert.ToBase64String(sig),
            });
        }

        var doc = new JsonObject
        {
            ["runbookId"] = "RB-MASTER-SOVEREIGN-ARMED-V1",
            ["requestedAction"] = "ARM_MASTER_SOVEREIGN_FULL_STACK_V1",
            ["canonicalPayloadFields"] = new JsonArray("runbookId", "requestedAction"),
            ["quorumPolicy"] = new JsonObject { ["quorumSize"] = 3 },
            ["authorizedSigners"] = new JsonArray(signers.Select(s =>
                (JsonNode)new JsonObject
                {
                    ["signerId"] = s.id,
                    ["role"] = "sovereign",
                    ["publicKey"] = Convert.ToBase64String(s.pub.GetEncoded()),
                }).ToArray()),
            ["signatures"] = signatures,
        };
        var path = Path.Combine(_dir, "QUORUM_REQUEST_TEST.json");
        File.WriteAllText(path, doc.ToJsonString());
        return path;
    }

    private IDictionary<string, string?> BypassSettings(string? artifactPath) =>
        new Dictionary<string, string?>
        {
            ["PnrControlPlane:ShadowAttestation:BypassForDrillOnly"] = "true",
            ["PnrControlPlane:ShadowAttestation:BypassApprovalReason"] = "drill environment",
            ["PnrControlPlane:ShadowAttestation:BypassApprovalArtifact"] = artifactPath,
            ["PnrControlPlane:ShadowAttestation:EvidenceDirectory"] = _dir,
        };

    [Fact]
    public async Task BareDrillFlag_WithoutQuorum_IsRejected()
    {
        var v = Validator(BypassSettings(null));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
        Assert.False(result.DrillBypassApproved);
    }

    [Fact]
    public async Task DrillBypass_WithCorruptQuorumSignature_IsRejected()
    {
        var path = WriteQuorumArtifact(corruptSignature: true);
        var v = Validator(BypassSettings(path));
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
    }

    [Fact]
    public async Task DrillBypass_WithMissingApprovalArtifact_IsRejected()
    {
        var settings = BypassSettings(Path.Combine(_dir, "absent.json"));
        var v = Validator(settings);
        var result = await v.ValidateAsync();
        Assert.False(result.IsValid);
    }

    [Fact]
    public async Task DrillBypass_WithValidQuorum_IsAccepted()
    {
        var path = WriteQuorumArtifact();
        var v = Validator(BypassSettings(path));
        var result = await v.ValidateAsync();
        Assert.True(result.IsValid, string.Join("; ", result.Failures));
        Assert.True(result.DrillBypassApproved);
    }
}
