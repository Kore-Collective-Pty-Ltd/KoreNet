using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Trace;

/// <summary>
/// Returns the latest recorded status for a settlement. A settlement with no recorded trail
/// reports UNKNOWN - never an assertion that funds settled.
/// </summary>
public sealed class SettlementStatusFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "settlement-status";

    [Function("settlement-status")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/settlement-status")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var settlementId = Require(body, "settlementId");
            var record = await Store.GetAsync("settlement-trace", settlementId, ct);
            var steps = record?["steps"] as JsonArray;
            if (steps is null || steps.Count == 0)
            {
                return CanonicalOutcome.Ok("STATUS_UNKNOWN", new { settlementId, recorded = false });
            }

            var last = (JsonObject)steps[^1]!;
            return CanonicalOutcome.Ok("STATUS_REPORTED", new
            {
                settlementId,
                lastReportedStep = last["step"]?.GetValue<string>(),
                reportedUtc = last["reportedUtc"]?.GetValue<DateTimeOffset>(),
                stepCount = steps.Count,
                // Reported, not verified: this surface cannot confirm value transfer.
                settlementVerified = false,
                fundsMovedByHandler = false,
            });
        }, ct);
}
