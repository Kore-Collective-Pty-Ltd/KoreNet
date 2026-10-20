using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Recon;

/// <summary>
/// Compares two caller-supplied records field by field. A declared field list keeps the match
/// honest; matching nothing would claim agreement on evidence nobody supplied.
/// </summary>
public sealed class ReconciliationMatchFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "reconciliation-match";

    internal const string BreakKind = "recon-break";

    [Function("reconciliation-match")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/reconciliation-match")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var internalRecord = Obj(body, "internal") ?? throw new CanonicalRefusalException("INTERNAL_MISSING");
            var externalRecord = Obj(body, "external") ?? throw new CanonicalRefusalException("EXTERNAL_MISSING");
            var fields = Arr(body, "fields")?.Select(f => f?.GetValue<string>())
                .Where(f => !string.IsNullOrEmpty(f)).Select(f => f!).ToArray()
                ?? throw new CanonicalRefusalException("FIELDS_MISSING");
            if (fields.Length == 0)
            {
                return CanonicalOutcome.Refuse("FIELDS_EMPTY");
            }

            var mismatches = fields
                .Where(f => !JsonNode.DeepEquals(internalRecord[f], externalRecord[f]))
                .ToArray();
            var reconId = $"recon-{Guid.NewGuid():N}";

            if (mismatches.Length == 0)
            {
                return CanonicalOutcome.Ok("MATCHED", new { reconId, comparedFields = fields });
            }

            await Store.PutAsync(BreakKind, reconId, Record(reconId,
                ("state", "OPEN"), ("mismatchedFields", new JsonArray(
                    mismatches.Select(f => (JsonNode)JsonValue.Create(f)!).ToArray())),
                ("correlationId", ctx.CorrelationId), ("recordedUtc", ctx.ReceivedUtc)), ct);
            return CanonicalOutcome.Ok("BREAK_DETECTED", new { reconId, mismatchedFields = mismatches });
        }, ct);
}
