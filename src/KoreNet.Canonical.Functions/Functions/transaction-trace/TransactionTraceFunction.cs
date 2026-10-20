using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Trace;

/// <summary>
/// Shared trace ledger: appends a reported step when the caller supplies one, otherwise returns
/// the recorded trail. A recorded step is a report, not a verified transition - nothing here
/// confirms a payment posted or a settlement completed.
/// </summary>
internal static class TraceLedger
{
    internal static async Task<CanonicalOutcome> Record(
        ICanonicalRecordStore store, string kind, string idField, JsonObject body,
        CanonicalContext ctx, CancellationToken ct)
    {
        var id = body[idField]?.GetValue<string>();
        if (string.IsNullOrEmpty(id))
        {
            return CanonicalOutcome.Refuse($"{idField.ToUpperInvariant()}_MISSING");
        }

        var record = await store.GetAsync(kind, id, ct)
            ?? new JsonObject { ["id"] = id, ["steps"] = new JsonArray() };
        var steps = (JsonArray)record["steps"]!;

        var step = body["step"]?.GetValue<string>();
        if (!string.IsNullOrEmpty(step))
        {
            steps.Add(new JsonObject
            {
                ["step"] = step,
                ["source"] = body["source"]?.GetValue<string>(),
                ["detail"] = body["detail"]?.GetValue<string>(),
                ["reportedUtc"] = ctx.ReceivedUtc,
                ["correlationId"] = ctx.CorrelationId,
            });
            await store.PutAsync(kind, id, record, ct);
            return CanonicalOutcome.Ok("TRACE_STEP_RECORDED",
                new { id, step, stepCount = steps.Count, verified = false });
        }

        if (steps.Count == 0)
        {
            return CanonicalOutcome.Refuse("TRACE_NOT_FOUND", new { id });
        }

        return CanonicalOutcome.Ok("TRACE_RETURNED",
            new { id, steps = steps.DeepClone(), verified = false });
    }
}

/// <summary>Reports or returns the recorded trace for a transaction.</summary>
public sealed class TransactionTraceFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "transaction-trace";

    [Function("transaction-trace")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/transaction-trace")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req,
            (body, ctx) => TraceLedger.Record(Store, "transaction-trace", "transactionId", body, ctx, ct), ct);
}
