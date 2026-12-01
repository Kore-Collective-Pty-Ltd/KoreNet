using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Errors;

/// <summary>
/// Lists recorded error sightings matching a fingerprint or correlation id. Read-only over the
/// dedupe store - correlation is evidence, not a merge.
/// </summary>
public sealed class ErrorCorrelateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "error-correlate";

    [Function("error-correlate")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/error-correlate")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var fingerprint = Str(body, "fingerprint");
            var correlationId = Str(body, "correlationId");
            if (fingerprint is null && correlationId is null)
            {
                return CanonicalOutcome.Refuse("CORRELATION_KEY_MISSING");
            }

            var all = await Store.ListAsync(ErrorNormalizeFunction.Kind, ct);
            var matches = all.Where(r =>
                    (fingerprint is not null && r["fingerprint"]?.GetValue<string>() == fingerprint)
                    || (correlationId is not null && r["lastCorrelationId"]?.GetValue<string>() == correlationId))
                .Select(r => new
                {
                    fingerprint = r["fingerprint"]?.GetValue<string>(),
                    count = r["count"]?.GetValue<long>(),
                    severity = r["severity"]?.GetValue<string>(),
                    lastSeenUtc = r["lastSeenUtc"]?.GetValue<DateTimeOffset>(),
                }).ToArray();

            return CanonicalOutcome.Ok("CORRELATED", new { matches, matchCount = matches.Length });
        }, ct);
}
