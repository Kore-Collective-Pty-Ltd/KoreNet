using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Bpm;

/// <summary>
/// Routes an OPEN case to the queue its process type declares. Routing writes the queue on the
/// case record and transitions it to ROUTED.
/// </summary>
public sealed class BpmRouteFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "bpm-route";

    [Function("bpm-route")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/bpm-route")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var caseId = Require(body, "caseId");
            var record = await Store.GetAsync(BpmCreateFunction.Kind, caseId, ct)
                ?? throw new CanonicalRefusalException("CASE_NOT_FOUND");
            if (record["state"]!.GetValue<string>() != "OPEN")
            {
                return CanonicalOutcome.Refuse("CASE_NOT_OPEN",
                    new { caseId, state = record["state"]!.GetValue<string>() });
            }

            var queue = BpmCreateFunction.Processes[record["processType"]!.GetValue<string>()].Queue;
            record["state"] = "ROUTED";
            record["queue"] = queue;
            ((JsonArray)record["events"]!).Add(new JsonObject
            {
                ["atUtc"] = ctx.ReceivedUtc, ["event"] = "routed", ["queue"] = queue,
                ["correlationId"] = ctx.CorrelationId,
            });
            await Store.PutAsync(BpmCreateFunction.Kind, caseId, record, ct);
            return CanonicalOutcome.Ok("CASE_ROUTED", new { caseId, queue });
        }, ct);
}
