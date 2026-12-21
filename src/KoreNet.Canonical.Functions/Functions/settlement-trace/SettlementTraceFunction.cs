using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Trace;

/// <summary>
/// Reports or returns the recorded trace for a settlement. Recorded steps are caller reports -
/// the function never claims settlement completed.
/// </summary>
public sealed class SettlementTraceFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "settlement-trace";

    [Function("settlement-trace")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/settlement-trace")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req,
            (body, ctx) => TraceLedger.Record(Store, "settlement-trace", "settlementId", body, ctx, ct), ct);
}
