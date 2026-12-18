using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Bpm;

/// <summary>
/// Adds or completes a task on an active case. Completion marks the task done on the record;
/// it does not do the task's work.
/// </summary>
public sealed class BpmTaskFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "bpm-task";

    private static readonly string[] Active = ["ROUTED", "IN_PROGRESS", "ESCALATED"];

    [Function("bpm-task")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/bpm-task")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var caseId = Require(body, "caseId");
            var op = Require(body, "op").ToLowerInvariant();
            if (op is not ("add" or "complete"))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_TASK_OP", new { op });
            }

            var record = await Store.GetAsync(BpmCreateFunction.Kind, caseId, ct)
                ?? throw new CanonicalRefusalException("CASE_NOT_FOUND");
            var state = record["state"]!.GetValue<string>();
            if (!Active.Contains(state))
            {
                return CanonicalOutcome.Refuse("CASE_NOT_ACTIVE", new { caseId, state });
            }

            var tasks = (JsonArray)record["tasks"]!;
            if (op == "add")
            {
                var description = Require(body, "description");
                var taskId = $"task-{Guid.NewGuid():N}";
                tasks.Add(new JsonObject
                {
                    ["id"] = taskId, ["description"] = description, ["done"] = false,
                    ["createdUtc"] = ctx.ReceivedUtc,
                });
                await Store.PutAsync(BpmCreateFunction.Kind, caseId, record, ct);
                return CanonicalOutcome.Ok("TASK_ADDED", new { caseId, taskId });
            }

            var completeId = Require(body, "taskId");
            var task = tasks.OfType<JsonObject>()
                .FirstOrDefault(t => t["id"]?.GetValue<string>() == completeId)
                ?? throw new CanonicalRefusalException("TASK_NOT_FOUND");
            task["done"] = true;
            task["completedUtc"] = ctx.ReceivedUtc;
            task["correlationId"] = ctx.CorrelationId;
            await Store.PutAsync(BpmCreateFunction.Kind, caseId, record, ct);
            return CanonicalOutcome.Ok("TASK_COMPLETED", new { caseId, taskId = completeId });
        }, ct);
}
