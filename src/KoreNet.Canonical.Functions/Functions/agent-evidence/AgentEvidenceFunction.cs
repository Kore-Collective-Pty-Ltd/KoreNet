using System.Security.Cryptography;
using System.Text;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Records an agent evidence reference with a content digest. Recording a reference is not
/// verification; the digest is computed over what was supplied, not asserted as external truth.
/// </summary>
public sealed class AgentEvidenceFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-evidence";

    private const string Kind = "agent-evidence";

    [Function("agent-evidence")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-evidence")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var agentId = Require(body, "agentId");
            var evidenceRef = Require(body, "evidenceRef");
            var digest = Convert.ToHexString(
                SHA256.HashData(Encoding.UTF8.GetBytes($"{agentId}|{evidenceRef}|{ctx.ReceivedUtc:O}")))
                .ToLowerInvariant();
            var id = $"ev-{digest[..16]}";

            await Store.PutAsync(Kind, id, Record(id,
                ("agentId", agentId), ("evidenceRef", evidenceRef),
                ("digest", digest), ("correlationId", ctx.CorrelationId),
                ("recordedUtc", ctx.ReceivedUtc)), ct);

            return CanonicalOutcome.Ok("EVIDENCE_RECORDED",
                new { evidenceId = id, agentId, digest, externallyVerified = false });
        }, ct);
}
