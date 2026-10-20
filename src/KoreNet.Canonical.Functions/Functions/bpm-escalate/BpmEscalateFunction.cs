using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Bpm;

/// <summary>
/// Escalates an active case to ESCALATED with a reason and emits the alert event. Escalation
/// records intent; a human picks it up from the queue.
/// </summary>
public sealed class BpmEscalateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "bpm-escalate";

    private static readonly string[] Escalatable = ["ROUTED", "IN_PROGRESS"];

    [Function("bpm-escalate")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/bpm-escalate")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var caseId = Require(body, "caseId");
            var reason = Require(body, "reason");
            var record = await Store.GetAsync(BpmCreateFunction.Kind, caseId, ct)
                ?? throw new CanonicalRefusalException("CASE_NOT_FOUND");
            var state = record["state"]!.GetValue<string>();
            if (!Escalatable.Contains(state))
            {
                return CanonicalOutcome.Refuse("CASE_NOT_ESCALATABLE", new { caseId, state });
            }

            record["state"] = "ESCALATED";
            ((JsonArray)record["events"]!).Add(new JsonObject
            {
                ["atUtc"] = ctx.ReceivedUtc, ["event"] = "escalated", ["reason"] = reason,
                ["correlationId"] = ctx.CorrelationId,
            });
            await Store.PutAsync(BpmCreateFunction.Kind, caseId, record, ct);
            return CanonicalOutcome.Ok("CASE_ESCALATED", new { caseId, reason, queue = record["queue"] });
        }, ct);
}
