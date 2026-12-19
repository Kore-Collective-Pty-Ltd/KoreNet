using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Grpc.Core;
using Grpc.Net.Client;
using KoreNet.AzureSql.Grpc;

// Submits production evidence artefacts, dimension assessments, and
// re-evaluations to the Omega certification registry, driven by a JSON spec:
//
//   {
//     "evidence":    [ { "capabilityId","evidenceType","dimension","provenance",
//                        "sha256","uri","scope","producer","retentionPolicy",
//                        "issuedAt","expiresAt","detail" } ],
//     "assessments": [ { "capabilityId","dimension","outcome",
//                        "evidenceRootSha256","evaluatedBy","detail" } ],
//     "drift":       [ { "capabilityId","signalType","severity","source","detail" } ],
//     "resolveDrift":[ { "capabilityId","signalType","source","resolution" } ],
//     "evaluate":    [ "OMEGA-01", ... ]
//   }
//
// Environment:
//   OMEGA_CERTIFICATION_GRPC_ENDPOINT — required; fails closed without it.
//   OMEGA_EVIDENCE_SPEC               — spec path (default: spec.json beside exe).
//
// Exit codes: 0 submitted; 2 configuration missing/invalid; 3 any RPC failed.

var endpoint = Environment.GetEnvironmentVariable("OMEGA_CERTIFICATION_GRPC_ENDPOINT");
if (string.IsNullOrWhiteSpace(endpoint))
{
    Console.Error.WriteLine("OMEGA_CERTIFICATION_GRPC_ENDPOINT is required");
    return 2;
}

var specPath = Environment.GetEnvironmentVariable("OMEGA_EVIDENCE_SPEC")
    ?? Path.Combine(AppContext.BaseDirectory, "spec.json");
if (!File.Exists(specPath))
{
    Console.Error.WriteLine($"spec not found: {specPath}");
    return 2;
}

using var doc = JsonDocument.Parse(await File.ReadAllTextAsync(specPath));
var root = doc.RootElement;

using var channel = GrpcChannel.ForAddress(endpoint);
var client = new OmegaCertificationService.OmegaCertificationServiceClient(channel);

// The hardened boundary authenticates callers by HMAC proof, not a bearer
// token: x-kore-caller/-timestamp/-nonce/-proof, where the proof is the
// HMAC-SHA256 (hex) of UTF8(caller + timestamp + nonce) under the shared
// boundary key. Credentials regenerate per call — the five-minute timestamp
// skew window is per-proof, and a long spec must not die mid-run because the
// first proof aged out.
//
//   OMEGA_CERT_CALLER              — caller identity; must hold the boundary
//                                    role for whatever the spec submits
//                                    (omega-scan-pipeline for scan evidence).
//   OMEGA_CERT_CALLER_HMAC_KEY_B64 — shared boundary key (kip-vault-seal:
//                                    cert-caller-hmac-key-b64).
//   OMEGA_GRPC_TOKEN               — legacy unsigned token, pre-hardening local
//                                    development only.
var callerIdentity = Environment.GetEnvironmentVariable("OMEGA_CERT_CALLER");
var callerKeyB64 = Environment.GetEnvironmentVariable("OMEGA_CERT_CALLER_HMAC_KEY_B64");
var token = Environment.GetEnvironmentVariable("OMEGA_GRPC_TOKEN");
byte[]? callerKey = null;
if (!string.IsNullOrWhiteSpace(callerKeyB64))
{
    try
    {
        callerKey = Convert.FromBase64String(callerKeyB64);
    }
    catch (FormatException)
    {
        Console.Error.WriteLine("OMEGA_CERT_CALLER_HMAC_KEY_B64 is not valid base64");
        return 2;
    }
}

Metadata? Headers()
{
    if (!string.IsNullOrWhiteSpace(callerIdentity) && callerKey is not null)
    {
        var timestamp = DateTimeOffset.UtcNow.ToString("O");
        var nonce = Guid.NewGuid().ToString("N");
        var payload = Encoding.UTF8.GetBytes(callerIdentity + timestamp + nonce);
        var proof = Convert.ToHexString(HMACSHA256.HashData(callerKey, payload)).ToLowerInvariant();
        return new Metadata
        {
            { "x-kore-caller", callerIdentity },
            { "x-kore-caller-timestamp", timestamp },
            { "x-kore-caller-nonce", nonce },
            { "x-kore-caller-proof", proof },
        };
    }

    return string.IsNullOrWhiteSpace(token)
        ? null
        : new Metadata { { "x-omega-cert-token", token } };
}

var failures = 0;
string Str(JsonElement e, string k) => e.TryGetProperty(k, out var v) ? v.GetString() ?? "" : "";

if (root.TryGetProperty("evidence", out var evidence))
{
    foreach (var ev in evidence.EnumerateArray())
    {
        var req = new SubmitOmegaEvidenceRequest
        {
            CapabilityId = Str(ev, "capabilityId"),
            EvidenceType = Str(ev, "evidenceType"),
            Dimension = Str(ev, "dimension"),
            Provenance = Str(ev, "provenance"),
            Sha256 = Str(ev, "sha256"),
            Uri = Str(ev, "uri"),
            Scope = Str(ev, "scope"),
            Producer = Str(ev, "producer"),
            RetentionPolicy = Str(ev, "retentionPolicy"),
            IssuedAt = Str(ev, "issuedAt"),
            ExpiresAt = Str(ev, "expiresAt"),
            Detail = Str(ev, "detail"),
            CorrelationId = $"ev-{Guid.NewGuid():N}",
        };
        try
        {
            await client.SubmitOmegaEvidenceAsync(req, Headers());
            Console.WriteLine($"evidence {req.CapabilityId}/{req.Dimension}: ok");
        }
        catch (Exception ex)
        {
            failures++;
            Console.Error.WriteLine($"evidence {req.CapabilityId}/{req.Dimension}: {ex.Message}");
        }
    }
}

if (root.TryGetProperty("assessments", out var assessments))
{
    foreach (var a in assessments.EnumerateArray())
    {
        var req = new RecordOmegaAssessmentRequest
        {
            CapabilityId = Str(a, "capabilityId"),
            Dimension = Str(a, "dimension"),
            Outcome = Str(a, "outcome"),
            EvidenceRootSha256 = Str(a, "evidenceRootSha256"),
            EvaluatedBy = Str(a, "evaluatedBy"),
            Detail = Str(a, "detail"),
            CorrelationId = $"as-{Guid.NewGuid():N}",
        };
        try
        {
            await client.RecordOmegaAssessmentAsync(req, Headers());
            Console.WriteLine($"assess {req.CapabilityId}/{req.Dimension} {req.Outcome}: ok");
        }
        catch (Exception ex)
        {
            failures++;
            Console.Error.WriteLine($"assess {req.CapabilityId}/{req.Dimension}: {ex.Message}");
        }
    }
}

// Drift runs before evaluation so a signal raised in the same spec is already
// open when the capability re-derives — a critical drift suspends in that pass.
if (root.TryGetProperty("drift", out var drift))
{
    foreach (var d in drift.EnumerateArray())
    {
        var req = new ReportOmegaDriftRequest
        {
            CapabilityId = Str(d, "capabilityId"),
            SignalType = Str(d, "signalType"),
            Severity = Str(d, "severity"),
            Source = Str(d, "source"),
            Detail = Str(d, "detail"),
            CorrelationId = $"dr-{Guid.NewGuid():N}",
        };
        try
        {
<<<<<<< origin/main
            await client.ReportOmegaDriftAsync(req, Headers());
=======
            await client.ReportOmegaDriftAsync(req, headers);
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            Console.WriteLine($"drift {req.CapabilityId} {req.SignalType}/{req.Severity}: ok");
        }
        catch (Exception ex)
        {
            failures++;
            Console.Error.WriteLine($"drift {req.CapabilityId} {req.SignalType}: {ex.Message}");
        }
    }
}

// Resolution runs after reporting so one spec can rotate a signal set: report
// the conditions that still hold, then close the ones that no longer do.
if (root.TryGetProperty("resolveDrift", out var resolveDrift))
{
    foreach (var d in resolveDrift.EnumerateArray())
    {
        var req = new ResolveOmegaDriftRequest
        {
            CapabilityId = Str(d, "capabilityId"),
            SignalType = Str(d, "signalType"),
            Source = Str(d, "source"),
            Resolution = Str(d, "resolution"),
            CorrelationId = $"rd-{Guid.NewGuid():N}",
        };
        try
        {
<<<<<<< origin/main
            await client.ResolveOmegaDriftAsync(req, Headers());
=======
            await client.ResolveOmegaDriftAsync(req, headers);
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
            Console.WriteLine($"resolve {req.CapabilityId} {req.SignalType} from {req.Source}: ok");
        }
        catch (Exception ex)
        {
            failures++;
            Console.Error.WriteLine($"resolve {req.CapabilityId} {req.SignalType}: {ex.Message}");
        }
    }
}

if (root.TryGetProperty("evaluate", out var eval))
{
    foreach (var id in eval.EnumerateArray())
    {
        try
        {
            var r = await client.EvaluateOmegaCapabilityAsync(new EvaluateOmegaRequest
            {
                CapabilityId = id.GetString() ?? "",
                EvaluatedBy = "omega-evidence-client",
                CorrelationId = $"eval-{Guid.NewGuid():N}",
            }, Headers());
            Console.WriteLine($"eval {id.GetString()}: {r.DerivedStatus} dims={r.DimensionsPassing}/16 gates={r.GatesPassing}/8");
        }
        catch (Exception ex)
        {
            failures++;
            Console.Error.WriteLine($"eval {id.GetString()}: {ex.Message}");
        }
    }
}

if (root.TryGetProperty("mqsga", out var mqsga))
{
    var audit = new MqsgaAuditService.MqsgaAuditServiceClient(channel);
    var auditor = Str(mqsga, "auditor");
    var scope = Str(mqsga, "scope");
    var reviewerSha = Str(mqsga, "reviewerSha256");

    foreach (var capEl in mqsga.GetProperty("capabilities").EnumerateArray())
    {
        var capId = Str(capEl, "capabilityId");
        string engagementId;
        try
        {
            var eng = await audit.OpenMqsgaEngagementAsync(new OpenMqsgaEngagementRequest
            {
                CapabilityId = capId,
                Auditor = auditor,
                Scope = scope,
                CorrelationId = $"mq-{Guid.NewGuid():N}",
            }, Headers());
            engagementId = eng.EngagementId;
        }
        catch (Exception ex)
        {
            failures++;
            Console.Error.WriteLine($"mqsga {capId} open: {ex.Message}");
            continue;
        }

        foreach (var pkEl in capEl.GetProperty("evidencePks").EnumerateArray())
        {
            try
            {
                await audit.SubmitMqsgaReviewAsync(new SubmitMqsgaReviewRequest
                {
                    EngagementId = engagementId,
                    EvidencePk = pkEl.GetInt64(),
                    Outcome = "VERIFIED",
                    ReviewerSha256 = reviewerSha,
                    CorrelationId = $"mr-{Guid.NewGuid():N}",
                }, Headers());
            }
            catch (Exception ex)
            {
                failures++;
                Console.Error.WriteLine($"mqsga {capId} review {pkEl.GetInt64()}: {ex.Message}");
            }
        }

        try
        {
            var att = await audit.ConcludeMqsgaEngagementAsync(new ConcludeMqsgaEngagementRequest
            {
                EngagementId = engagementId,
                CorrelationId = $"mc-{Guid.NewGuid():N}",
            }, Headers());
            Console.WriteLine($"mqsga {capId}: {att.Verdict} c16={att.C16Recorded} sig={att.Signature?[..16]}");
        }
        catch (Exception ex)
        {
            failures++;
            Console.Error.WriteLine($"mqsga {capId} conclude: {ex.Message}");
        }
    }
}

if (root.TryGetProperty("decisions", out var decisions))
{
    foreach (var d in decisions.EnumerateArray())
    {
        var req = new RecordOmegaDecisionRequest
        {
            CapabilityId = Str(d, "capabilityId"),
            Decision = Str(d, "decision"),
            DecidedBy = Str(d, "decidedBy"),
            Detail = Str(d, "detail"),
            ReassessmentDue = Str(d, "reassessmentDue"),
            CorrelationId = $"dc-{Guid.NewGuid():N}",
        };
        try
        {
            var r = await client.RecordOmegaDecisionAsync(req, Headers());
            Console.WriteLine($"decision {req.CapabilityId} {req.Decision}: ok={r.Success} seal={r.SealPk} {r.Message}");
        }
        catch (Exception ex)
        {
            failures++;
            Console.Error.WriteLine($"decision {req.CapabilityId}: {ex.Message}");
        }
    }
}

return failures > 0 ? 3 : 0;
