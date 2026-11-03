using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Errors;

/// <summary>
/// Counts sightings of an error fingerprint. First sighting records NEW with count 1; repeats
/// report DUPLICATE with the running total. Suppression is a caller decision, not this function's.
/// </summary>
public sealed class ErrorDeduplicateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "error-deduplicate";

    [Function("error-deduplicate")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/error-deduplicate")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var fingerprint = Require(body, "fingerprint");
            var record = await Store.GetAsync(ErrorNormalizeFunction.Kind, fingerprint, ct);
            var seen = record?["count"]?.GetValue<long>() ?? 0;

            if (record is null)
            {
                record = Record(fingerprint,
                    ("fingerprint", fingerprint), ("count", 0L),
                    ("source", Str(body, "source")), ("code", Str(body, "code")),
                    ("severity", Str(body, "severity") ?? "medium"),
                    ("firstSeenUtc", ctx.ReceivedUtc));
            }

            record["count"] = seen + 1;
            record["lastSeenUtc"] = ctx.ReceivedUtc;
            record["lastCorrelationId"] = ctx.CorrelationId;
            await Store.PutAsync(ErrorNormalizeFunction.Kind, fingerprint, record, ct);

            return CanonicalOutcome.Ok(seen == 0 ? "NEW_ERROR" : "DUPLICATE_ERROR",
                new { fingerprint, count = seen + 1 });
        }, ct);
}
