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

var token = Environment.GetEnvironmentVariable("OMEGA_GRPC_TOKEN");
var headers = string.IsNullOrWhiteSpace(token)
    ? null
    : new Metadata { { "x-omega-cert-token", token } };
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
            await client.SubmitOmegaEvidenceAsync(req, headers);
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
            await client.RecordOmegaAssessmentAsync(req, headers);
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
            await client.ReportOmegaDriftAsync(req, headers);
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
            await client.ResolveOmegaDriftAsync(req, headers);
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
            }, headers);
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
            }, headers);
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
                }, headers);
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
            }, headers);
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
            var r = await client.RecordOmegaDecisionAsync(req, headers);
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
