using System.Security.Cryptography;
using System.Text;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Evidence;

/// <summary>
/// Seals an evidence record: binds its digest to the sealing timestamp and correlation. A
/// sealed record refuses re-sealing - a second seal would silently re-anchor changed content.
/// </summary>
public sealed class EvidenceSealFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "evidence-seal";

    [Function("evidence-seal")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/evidence-seal")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var evidenceId = Require(body, "evidenceId");
            var record = await Store.GetAsync(EvidenceCreateFunction.Kind, evidenceId, ct)
                ?? throw new CanonicalRefusalException("EVIDENCE_NOT_FOUND");
            if (record["sealed"]!.GetValue<bool>())
            {
                return CanonicalOutcome.Refuse("ALREADY_SEALED", new { evidenceId });
            }

            var seal = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
                $"{record["digest"]!.GetValue<string>()}|{ctx.ReceivedUtc:O}|{ctx.CorrelationId}")))
                .ToLowerInvariant();
            record["sealed"] = true;
            record["seal"] = seal;
            record["sealedUtc"] = ctx.ReceivedUtc;
            record["sealCorrelationId"] = ctx.CorrelationId;
            await Store.PutAsync(EvidenceCreateFunction.Kind, evidenceId, record, ct);
            return CanonicalOutcome.Ok("EVIDENCE_SEALED", new { evidenceId, seal });
        }, ct);
}
