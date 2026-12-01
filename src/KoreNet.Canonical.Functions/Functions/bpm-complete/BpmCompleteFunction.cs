using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Bpm;

/// <summary>
/// Completes a case only when every recorded task is done. An open task blocks completion rather
/// than being silently dropped.
/// </summary>
public sealed class BpmCompleteFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "bpm-complete";

    private static readonly string[] Completable = ["ROUTED", "IN_PROGRESS"];

    [Function("bpm-complete")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/bpm-complete")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var caseId = Require(body, "caseId");
            var record = await Store.GetAsync(BpmCreateFunction.Kind, caseId, ct)
                ?? throw new CanonicalRefusalException("CASE_NOT_FOUND");
            var state = record["state"]!.GetValue<string>();
            if (!Completable.Contains(state))
            {
                return CanonicalOutcome.Refuse("CASE_NOT_COMPLETABLE", new { caseId, state });
            }

            var open = ((JsonArray)record["tasks"]!).OfType<JsonObject>()
                .Where(t => t["done"]?.GetValue<bool>() == false)
                .Select(t => t["id"]!.GetValue<string>()).ToArray();
            if (open.Length > 0)
            {
                return CanonicalOutcome.Refuse("OPEN_TASKS_REMAIN", new { caseId, openTasks = open });
            }

            record["state"] = "COMPLETED";
            ((JsonArray)record["events"]!).Add(new JsonObject
            {
                ["atUtc"] = ctx.ReceivedUtc, ["event"] = "completed",
                ["correlationId"] = ctx.CorrelationId,
            });
            await Store.PutAsync(BpmCreateFunction.Kind, caseId, record, ct);
            return CanonicalOutcome.Ok("CASE_COMPLETED", new { caseId });
        }, ct);
}
