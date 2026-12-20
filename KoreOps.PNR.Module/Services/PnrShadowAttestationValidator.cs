using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreOps.PNR.Module.Models;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Crypto.Signers;

namespace KoreOps.PNR.Module.Services;

/// <summary>
/// Validates Section 8 shadow attestation prerequisites before sovereign GO-LIVE arming.
/// FAIL-CLOSED unless measured rehearsal evidence verifies or an explicit,
/// quorum-gated drill bypass is configured.
///
/// G-P1-005: this validator previously read ONLY static configuration
/// (<c>PnrControlPlane:ShadowAttestation:Completed</c> etc.) — arming could
/// proceed on a config override with no rehearsal ever run. It now requires
/// a signed <c>SHADOW_RUN_EVIDENCE</c> artifact produced by the real
/// side-effect-free rehearsal harness
/// (<c>tests/run_rb_master_sovereign_armed_shadow.py</c>), verified for:
///   * schema/shape and shadow-only safety flags (executeMode=false,
///     armed=false, writesSuppressed, externalDispatches=0),
///   * every rehearsal step PASS/SHADOW and result.allStepsPassed,
///   * evidenceHash = SHA-256 over the canonical JSON body,
///   * LICK HMAC-SHA256 signature over canonical JSON + "\n" + lickTimestamp,
///   * freshness within EvidenceMaxAgeDays,
///   * measured metrics meeting the configured thresholds.
///
/// A hand-written artifact cannot pass: the LICK key is never in the repo,
/// so fabrication requires the real signing key — and the artifact must
/// still describe a real side-effect-free run to satisfy the step checks.
///
/// The drill bypass (<c>BypassForDrillOnly=true</c>) is itself quorum-gated:
/// it additionally requires <c>BypassApprovalArtifact</c> pointing at a
/// QUORUM_REQUEST-style document whose Ed25519 signatures verify against
/// its authorized signers (>= quorumSize distinct signers) plus a non-empty
/// <c>BypassApprovalReason</c>. A bare config flag no longer bypasses.
/// </summary>
public interface IPnrShadowAttestationValidator
{
    Task<PnrShadowAttestationResult> ValidateAsync(CancellationToken ct = default);
}

public sealed class PnrShadowAttestationValidator : IPnrShadowAttestationValidator
{
    /// <summary>Artifact filename prefix emitted by the rehearsal harness.</summary>
    public const string EvidenceFilePrefix = "SHADOW_RUN_EVIDENCE_";

    /// <summary>Canonical schema tag the harness stamps on every artifact.</summary>
    public const string EvidenceSchema = "korenet.shadow_run_evidence/v1";

    /// <summary>LICK signature fields excluded from both hash and signature bodies.</summary>
    private static readonly string[] LickFields =
        { "lickTimestamp", "lickKeyId", "lickAlgorithm", "lickSignature" };

    private static readonly string[] EvidenceHashExcluded =
        new[] { "evidenceHash" }.Concat(LickFields).ToArray();

    private static readonly HashSet<string> PassingStepStatuses =
        new(StringComparer.Ordinal) { "PASS", "SHADOW" };

    private readonly IConfiguration _configuration;
    private readonly ILogger<PnrShadowAttestationValidator> _logger;

    public PnrShadowAttestationValidator(IConfiguration configuration, ILogger<PnrShadowAttestationValidator> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public Task<PnrShadowAttestationResult> ValidateAsync(CancellationToken ct = default)
    {
        var failures = new List<string>();
        var section = _configuration.GetSection("PnrControlPlane:ShadowAttestation");

        if (section.GetValue<bool>("BypassForDrillOnly"))
        {
            var bypass = VerifyDrillBypass(section, failures);
            if (bypass)
            {
                _logger.LogWarning(
                    "PNR shadow attestation BYPASSED — quorum-gated drill approval verified");
                return Task.FromResult(new PnrShadowAttestationResult
                {
                    IsValid = true,
                    Failures = failures,
                    DrillBypassApproved = true
                });
            }
            _logger.LogError(
                "PNR shadow attestation drill bypass REFUSED — quorum approval invalid: {Failures}",
                string.Join("; ", failures));
            // Fall through: bypass refused, measured evidence may still pass.
            failures.Clear();
        }

        var evidence = VerifyShadowRunEvidence(section, failures);

        var isValid = failures.Count == 0;
        if (!isValid)
            _logger.LogError("PNR shadow attestation FAILED: {Failures}", string.Join("; ", failures));

        return Task.FromResult(new PnrShadowAttestationResult
        {
            IsValid = isValid,
            Failures = failures,
            EvidenceArtifactPath = evidence?.Path,
            EvidenceRunUtc = evidence?.RunUtc
        });
    }

    // ------------------------------------------------------------------
    // Measured evidence path
    // ------------------------------------------------------------------

    private sealed record EvidenceInfo(string Path, string RunUtc);

    private EvidenceInfo? VerifyShadowRunEvidence(IConfigurationSection section, List<string> failures)
    {
        var runbookId = section["EvidenceRunbookId"] ?? "RB-MASTER-SOVEREIGN-ARMED-V1";
        var directory = ResolveEvidenceDirectory(section);
        if (directory is null)
        {
            failures.Add("shadow evidence directory not configured " +
                         "(PnrControlPlane:ShadowAttestation:EvidenceDirectory or " +
                         "PNR_SHADOW_EVIDENCE_DIR) — cannot verify rehearsal");
            return null;
        }
        if (!Directory.Exists(directory))
        {
            failures.Add($"shadow evidence directory does not exist: {directory}");
            return null;
        }

        var candidates = Directory.GetFiles(directory, $"{EvidenceFilePrefix}{runbookId}*.json");
        if (candidates.Length == 0)
        {
            failures.Add($"no SHADOW_RUN_EVIDENCE artifact for {runbookId} under {directory} " +
                         "(run tests/run_rb_master_sovereign_armed_shadow.py)");
            return null;
        }

        // Latest by runUtc; fall back to filename ordering for unparseable docs.
        var scored = candidates
            .Select(p => (Path: p, RunUtc: TryReadRunUtc(p)))
            .OrderByDescending(t => t.RunUtc ?? string.Empty, StringComparer.Ordinal)
            .ThenByDescending(t => Path.GetFileName(t.Path), StringComparer.Ordinal)
            .ToList();

        var latest = scored[0];
        var doc = TryLoadJson(latest.Path);
        if (doc is null)
        {
            failures.Add($"latest shadow evidence artifact unparseable: {Path.GetFileName(latest.Path)}");
            return null;
        }

        var root = doc.RootElement;
        EvidenceInfo? info = null;

        // --- shape + shadow-only safety flags -------------------------------
        if (!StringEquals(root, "schema", EvidenceSchema))
            failures.Add($"evidence schema mismatch (expected {EvidenceSchema})");
        if (!StringEquals(root, "runbookId", runbookId))
            failures.Add($"evidence runbookId mismatch (expected {runbookId})");
        if (!StringEquals(root, "mode", "SHADOW_ONLY"))
            failures.Add("evidence mode is not SHADOW_ONLY");
        RequireBool(root, "shadowMode", true, failures);
        RequireBool(root, "executeMode", false, failures);
        RequireBool(root, "armed", false, failures);
        RequireBool(root, "armPerformed", false, failures);
        RequireBool(root, "failClosed", true, failures);
        RequireBool(root, "writesSuppressed", true, failures);
        RequireBool(root, "movesMoney", false, failures);

        var external = GetInt(root, "externalDispatches");
        if (external != 0)
            failures.Add($"evidence reports {external} real external dispatch(es)");

        // --- steps + result --------------------------------------------------
        CheckSteps(root, failures);
        CheckResult(root, failures);

        // --- freshness --------------------------------------------------------
        var maxAgeDays = section.GetValue<int?>("EvidenceMaxAgeDays") ?? 30;
        var runUtcRaw = GetString(root, "runUtc") ?? latest.RunUtc;
        if (runUtcRaw is not null
            && DateTimeOffset.TryParse(runUtcRaw, out var runUtc))
        {
            info = new EvidenceInfo(latest.Path, runUtcRaw);
            if (maxAgeDays > 0 && DateTimeOffset.UtcNow - runUtc > TimeSpan.FromDays(maxAgeDays))
                failures.Add($"shadow evidence is stale: runUtc={runUtcRaw} " +
                             $"maxAgeDays={maxAgeDays}");
        }
        else
        {
            failures.Add("shadow evidence runUtc missing or unparseable");
        }

        // --- evidenceHash -----------------------------------------------------
        VerifyEvidenceHash(root, failures);

        // --- LICK HMAC-SHA256 signature ---------------------------------------
        VerifyLickSignature(root, section, failures);

        // --- measured metrics vs configured thresholds -------------------------
        CheckMetrics(root, section, failures);

        return info;
    }

    private static string? ResolveEvidenceDirectory(IConfigurationSection section)
    {
        var configured = section["EvidenceDirectory"];
        if (!string.IsNullOrWhiteSpace(configured))
            return configured;
        var env = Environment.GetEnvironmentVariable("PNR_SHADOW_EVIDENCE_DIR");
        if (!string.IsNullOrWhiteSpace(env))
            return env;
        var fallback = Path.Combine(Directory.GetCurrentDirectory(),
            "docs", "runbooks", "evidence");
        return Directory.Exists(fallback) ? fallback : null;
    }

    private static JsonDocument? TryLoadJson(string path)
    {
        try
        {
            var text = File.ReadAllText(path);
            return JsonDocument.Parse(text);
        }
        catch (Exception)
        {
            return null;
        }
    }

    private static string? TryReadRunUtc(string path)
    {
        try
        {
            using var doc = JsonDocument.Parse(File.ReadAllText(path));
            return doc.RootElement.TryGetProperty("runUtc", out var p)
                && p.ValueKind == JsonValueKind.String ? p.GetString() : null;
        }
        catch (Exception)
        {
            return null;
        }
    }

    private static void CheckSteps(JsonElement root, List<string> failures)
    {
        if (!root.TryGetProperty("steps", out var steps) || steps.ValueKind != JsonValueKind.Array)
        {
            failures.Add("evidence has no steps array");
            return;
        }
        var anyPass = false;
        var count = 0;
        foreach (var step in steps.EnumerateArray())
        {
            count++;
            var status = step.TryGetProperty("status", out var s) && s.ValueKind == JsonValueKind.String
                ? s.GetString() : null;
            if (status is null || !PassingStepStatuses.Contains(status))
            {
                var id = step.TryGetProperty("id", out var i) && i.ValueKind == JsonValueKind.String
                    ? i.GetString() : "?";
                failures.Add($"rehearsal step {id} did not pass (status={status ?? "missing"})");
                continue;
            }
            if (status == "PASS") anyPass = true;
        }
        if (count == 0)
            failures.Add("evidence steps array is empty");
        if (!anyPass)
            failures.Add("evidence contains no PASS step — rehearsal did not measure anything");
    }

    private static void CheckResult(JsonElement root, List<string> failures)
    {
        if (!root.TryGetProperty("result", out var result)
            || result.ValueKind != JsonValueKind.Object)
        {
            failures.Add("evidence has no result object");
            return;
        }
        if (!result.TryGetProperty("allStepsPassed", out var ok)
            || ok.ValueKind != JsonValueKind.True)
        {
            failures.Add("evidence result.allStepsPassed is not true");
        }
    }

    private void VerifyEvidenceHash(JsonElement root, List<string> failures)
    {
        if (!root.TryGetProperty("evidenceHash", out var hashEl)
            || hashEl.ValueKind != JsonValueKind.String)
        {
            failures.Add("evidenceHash missing");
            return;
        }
        var provided = hashEl.GetString() ?? string.Empty;
        var body = StripFields(root, EvidenceHashExcluded);
        var canonical = PnrCanonicalJson.Write(body);
        var computed = Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
        if (!FixedTimeEqualsHex(computed, provided))
            failures.Add("evidenceHash mismatch — artifact content does not match its recorded hash");
    }

    private void VerifyLickSignature(JsonElement root, IConfigurationSection section, List<string> failures)
    {
        if (!root.TryGetProperty("lickSignature", out var sigEl)
            || sigEl.ValueKind != JsonValueKind.String
            || string.IsNullOrWhiteSpace(sigEl.GetString()))
        {
            failures.Add("evidence carries no LICK signature — unsigned artifacts are not evidence");
            return;
        }
        if (!root.TryGetProperty("lickTimestamp", out var tsEl)
            || !tsEl.TryGetInt64(out var ts))
        {
            failures.Add("evidence lickTimestamp missing or not an integer");
            return;
        }

        var key = ResolveHmacKey(section);
        if (key is null)
        {
            failures.Add("no LICK HMAC key configured for evidence verification " +
                         "(PnrControlPlane:ShadowAttestation:EvidenceHmacKey, " +
                         "LICK:HmacKey, KORE_LICK_HMAC_KEY)");
            return;
        }

        var signed = StripFields(root, LickFields);
        var canonical = PnrCanonicalJson.Write(signed);
        var expected = LickHmacHex(key, canonical, ts);
        var provided = sigEl.GetString()!.Trim().ToLowerInvariant();
        if (!FixedTimeEqualsHex(expected, provided))
            failures.Add("LICK signature verification failed — evidence was not " +
                         "produced by the configured rehearsal signer");
    }

    private void CheckMetrics(JsonElement root, IConfigurationSection section, List<string> failures)
    {
        if (!root.TryGetProperty("metrics", out var metrics)
            || metrics.ValueKind != JsonValueKind.Object)
        {
            failures.Add("evidence has no measured metrics object");
            return;
        }

        // Threshold keys are policy (config); the VALUES compared are the
        // measured metrics inside the signed evidence — never config values.
        CheckMinMetric(metrics, "teamsVisibilityPercent",
            section.GetValue<int?>("TeamsVisibilityPercent") ?? 100, failures);
        CheckMinMetric(metrics, "crmAnchoringPercent",
            section.GetValue<int?>("CrmAnchoringPercent") ?? 100, failures);
        CheckMaxMetric(metrics, "silentApprovals",
            section.GetValue<int?>("SilentApprovals") ?? 0, failures);
        CheckMaxMetric(metrics, "unapprovedPayments",
            section.GetValue<int?>("UnapprovedPayments") ?? 0, failures);
        CheckMaxMetric(metrics, "unverifiedReleases",
            section.GetValue<int?>("UnverifiedReleases") ?? 0, failures);
    }

    private static void CheckMinMetric(JsonElement metrics,
        string name, int required, List<string> failures)
    {
        var actual = GetInt(metrics, name);
        if (actual is null)
            failures.Add($"measured metric {name} missing from evidence");
        else if (actual < required)
            failures.Add($"measured {name}={actual} below required {required}");
    }

    private static void CheckMaxMetric(JsonElement metrics,
        string name, int allowed, List<string> failures)
    {
        var actual = GetInt(metrics, name);
        if (actual is null)
            failures.Add($"measured metric {name} missing from evidence");
        else if (actual > allowed)
            failures.Add($"measured {name}={actual} exceeds allowed {allowed}");
    }

    // ------------------------------------------------------------------
    // Quorum-gated drill bypass
    // ------------------------------------------------------------------

    private bool VerifyDrillBypass(IConfigurationSection section, List<string> failures)
    {
        var reason = section["BypassApprovalReason"];
        if (string.IsNullOrWhiteSpace(reason))
            failures.Add("drill bypass requires BypassApprovalReason (audit trail)");

        var artifactPath = section["BypassApprovalArtifact"];
        if (string.IsNullOrWhiteSpace(artifactPath))
        {
            failures.Add("drill bypass requires BypassApprovalArtifact — a bare " +
                         "BypassForDrillOnly flag is not a quorum");
            return false;
        }
        if (!File.Exists(artifactPath))
        {
            failures.Add($"drill bypass approval artifact not found: {artifactPath}");
            return false;
        }

        JsonDocument? doc;
        try
        {
            doc = JsonDocument.Parse(File.ReadAllText(artifactPath));
        }
        catch (Exception ex)
        {
            failures.Add($"drill bypass approval artifact unparseable: {ex.Message}");
            return false;
        }

        using (doc)
        {
            var root = doc.RootElement;
            var distinct = VerifyQuorumSignatures(root, failures);
            var required = GetInt(root.TryGetProperty("quorumPolicy", out var qp) ? qp : default,
                "quorumSize") ?? 3;
            if (distinct < required)
            {
                failures.Add($"drill bypass quorum not met: {distinct} verified " +
                             $"distinct signers < required {required}");
                return false;
            }
            _logger.LogWarning(
                "PNR drill bypass quorum verified: {Distinct}/{Required} signers on {Artifact}",
                distinct, required, artifactPath);
            return failures.Count == 0;
        }
    }

    /// <summary>
    /// Verifies Ed25519 signatures on a QUORUM_REQUEST-style document using
    /// the same canonical message as <c>core.governance.armed_gate.verify_quorum</c>
    /// / <c>Scripts/rb_master_sovereign_armable_001.py</c>: canonical JSON of
    /// {canonicalPayloadFields} sorted/compact.
    /// Returns the count of distinct VERIFIED signerIds.
    /// </summary>
    private static int VerifyQuorumSignatures(JsonElement root, List<string> failures)
    {
        if (!root.TryGetProperty("canonicalPayloadFields", out var fields)
            || fields.ValueKind != JsonValueKind.Array)
        {
            failures.Add("quorum artifact has no canonicalPayloadFields");
            return 0;
        }
        var fieldNames = fields.EnumerateArray()
            .Where(f => f.ValueKind == JsonValueKind.String)
            .Select(f => f.GetString()!)
            .ToList();
        if (fieldNames.Count == 0)
        {
            failures.Add("quorum artifact canonicalPayloadFields is empty");
            return 0;
        }

        // Build {field: doc[field]} — missing fields are a failure.
        var payload = new Dictionary<string, JsonElement>(StringComparer.Ordinal);
        foreach (var name in fieldNames)
        {
            if (!root.TryGetProperty(name, out var v))
            {
                failures.Add($"quorum artifact missing canonical field: {name}");
                return 0;
            }
            payload[name] = v.Clone();
        }
        var canonicalPayload = PnrCanonicalJson.Write(
            JsonSerializer.SerializeToElement(payload));
        var message = Encoding.UTF8.GetBytes(canonicalPayload);

        var pubkeys = new Dictionary<string, string>(StringComparer.Ordinal);
        if (root.TryGetProperty("authorizedSigners", out var signers)
            && signers.ValueKind == JsonValueKind.Array)
        {
            foreach (var s in signers.EnumerateArray())
            {
                var id = GetString(s, "signerId");
                var pk = GetString(s, "publicKey");
                if (id is not null && pk is not null)
                    pubkeys[id] = pk;
            }
        }
        if (pubkeys.Count == 0)
        {
            failures.Add("quorum artifact has no authorizedSigners");
            return 0;
        }

        var verified = new HashSet<string>(StringComparer.Ordinal);
        if (root.TryGetProperty("signatures", out var sigs)
            && sigs.ValueKind == JsonValueKind.Array)
        {
            foreach (var sig in sigs.EnumerateArray())
            {
                var signerId = GetString(sig, "signerId");
                var sigB64 = GetString(sig, "signatureB64");
                if (signerId is null || sigB64 is null
                    || !pubkeys.TryGetValue(signerId, out var pubB64))
                    continue;
                if (VerifyEd25519(pubB64, sigB64, message))
                    verified.Add(signerId);
            }
        }
        return verified.Count;
    }

    private static bool VerifyEd25519(string publicKeyB64, string signatureB64, byte[] message)
    {
        try
        {
            var pubBytes = Convert.FromBase64String(publicKeyB64);
            var sigBytes = Convert.FromBase64String(signatureB64);
            var verifier = new Ed25519Signer();
            verifier.Init(false, new Ed25519PublicKeyParameters(pubBytes, 0));
            verifier.BlockUpdate(message, 0, message.Length);
            return verifier.VerifySignature(sigBytes);
        }
        catch (Exception)
        {
            return false;
        }
    }

    // ------------------------------------------------------------------
    // Shared helpers
    // ------------------------------------------------------------------

    private byte[]? ResolveHmacKey(IConfigurationSection section)
    {
        var secret = section["EvidenceHmacKey"]
            ?? _configuration["LICK:HmacKey"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
            ?? _configuration["KORE_LICK_HMAC_KEY"]
            ?? _configuration["Lick:HmacKey"];
        if (string.IsNullOrWhiteSpace(secret))
            return null;
        try
        {
            return Convert.FromBase64String(secret);
        }
        catch (FormatException)
        {
            return Encoding.UTF8.GetBytes(secret);
        }
    }

    /// <summary>
    /// LICK HMAC: HMAC-SHA256(key, canonical + "\n" + unixTimestamp) hex lower —
    /// identical to <c>Common.Fabric.Security.LickHmac.ComputeHexHmac</c> and
    /// the Python harness signer.
    /// </summary>
    internal static string LickHmacHex(byte[] key, string canonical, long unixTimestamp)
    {
        var data = Encoding.UTF8.GetBytes(canonical + "\n" + unixTimestamp.ToString(
            System.Globalization.CultureInfo.InvariantCulture));
        using var hmac = new HMACSHA256(key);
        return Convert.ToHexString(hmac.ComputeHash(data)).ToLowerInvariant();
    }

    /// <summary>
    /// Re-serializes a JsonElement minus the named top-level fields, for
    /// hash/signature body computation.
    /// </summary>
    private static JsonElement StripFields(JsonElement root, string[] excluded)
    {
        var excludedSet = new HashSet<string>(excluded, StringComparer.Ordinal);
        using var ms = new MemoryStream();
        using (var writer = new Utf8JsonWriter(ms))
        {
            writer.WriteStartObject();
            foreach (var prop in root.EnumerateObject())
            {
                if (excludedSet.Contains(prop.Name)) continue;
                prop.WriteTo(writer);
            }
            writer.WriteEndObject();
        }
        ms.Position = 0;
        using var doc = JsonDocument.Parse(ms.ToArray());
        return doc.RootElement.Clone();
    }

    private static bool FixedTimeEqualsHex(string a, string b)
    {
        var ba = Encoding.ASCII.GetBytes(a.Trim().ToLowerInvariant());
        var bb = Encoding.ASCII.GetBytes(b.Trim().ToLowerInvariant());
        return ba.Length == bb.Length
            && CryptographicOperations.FixedTimeEquals(ba, bb);
    }

    private static bool StringEquals(JsonElement root, string name, string expected) =>
        root.TryGetProperty(name, out var p)
        && p.ValueKind == JsonValueKind.String
        && string.Equals(p.GetString(), expected, StringComparison.Ordinal);

    private static void RequireBool(JsonElement root, string name, bool expected, List<string> failures)
    {
        if (!root.TryGetProperty(name, out var p)
            || (expected ? p.ValueKind != JsonValueKind.True : p.ValueKind != JsonValueKind.False))
            failures.Add($"evidence {name} must be {expected.ToString().ToLowerInvariant()}");
    }

    private static string? GetString(JsonElement el, string name) =>
        el.ValueKind == JsonValueKind.Object
        && el.TryGetProperty(name, out var p)
        && p.ValueKind == JsonValueKind.String
            ? p.GetString()
            : null;

    private static int? GetInt(JsonElement el, string name)
    {
        if (el.ValueKind != JsonValueKind.Object
            || !el.TryGetProperty(name, out var p))
            return null;
        return p.ValueKind switch
        {
            JsonValueKind.Number when p.TryGetInt32(out var i) => i,
            JsonValueKind.String when int.TryParse(p.GetString(), out var i) => i,
            _ => null
        };
    }
}
