using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Trace;

/// <summary>
/// Reports or returns the recorded trace for a payment. Recorded steps are caller reports -
/// the function has no rail access and verifies nothing.
/// </summary>
public sealed class PaymentTraceFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "payment-trace";

    [Function("payment-trace")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/payment-trace")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req,
            (body, ctx) => TraceLedger.Record(Store, "payment-trace", "paymentId", body, ctx, ct), ct);
}
