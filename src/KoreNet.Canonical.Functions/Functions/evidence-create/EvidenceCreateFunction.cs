using System.Security.Cryptography;
using System.Text;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Evidence;

/// <summary>
/// Records an evidence item with a SHA-256 content digest. The digest is computed over the
/// supplied content so evidence-verify can detect drift - creation asserts the record exists,
/// not that its content is true.
/// </summary>
public sealed class EvidenceCreateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "evidence-create";

    internal const string Kind = "evidence";

    internal static string Digest(string content) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(content))).ToLowerInvariant();

    [Function("evidence-create")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/evidence-create")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var evidenceType = Require(body, "evidenceType");
            var content = Require(body, "content");
            var digest = Digest(content);
            var id = $"evidence-{digest[..16]}";

            var existing = await Store.GetAsync(Kind, id, ct);
            if (existing is not null)
            {
                return CanonicalOutcome.Ok("EVIDENCE_EXISTS", new { evidenceId = id, digest });
            }

            await Store.PutAsync(Kind, id, Record(id,
                ("evidenceType", evidenceType), ("content", content), ("digest", digest),
                ("sealed", false), ("correlationId", ctx.CorrelationId),
                ("createdUtc", ctx.ReceivedUtc)), ct);
            return CanonicalOutcome.Ok("EVIDENCE_CREATED", new { evidenceId = id, digest });
        }, ct);
}
