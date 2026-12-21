using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Trace;

/// <summary>
/// Returns the latest recorded status for a payment. A payment with no recorded trail reports
/// UNKNOWN - never a guess and never an assertion the payment settled.
/// </summary>
public sealed class PaymentStatusFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "payment-status";

    [Function("payment-status")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/payment-status")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var paymentId = Require(body, "paymentId");
            var record = await Store.GetAsync("payment-trace", paymentId, ct);
            var steps = record?["steps"] as JsonArray;
            if (steps is null || steps.Count == 0)
            {
                return CanonicalOutcome.Ok("STATUS_UNKNOWN", new { paymentId, recorded = false });
            }

            var last = (JsonObject)steps[^1]!;
            return CanonicalOutcome.Ok("STATUS_REPORTED", new
            {
                paymentId,
                lastReportedStep = last["step"]?.GetValue<string>(),
                reportedUtc = last["reportedUtc"]?.GetValue<DateTimeOffset>(),
                stepCount = steps.Count,
                // Reported, not verified: this surface cannot confirm a bank posting.
                settlementVerified = false,
                bankConfirmationVerified = false,
            });
        }, ct);
}
