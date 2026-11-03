using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Project;

/// <summary>
/// Records a project action item with an owner and state. The record is tracking only - the
/// action's work is done by the owner, not the function.
/// </summary>
public sealed class ProjectActionFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "project-action";

    private static readonly string[] States = ["open", "done", "cancelled"];

    [Function("project-action")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/project-action")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var projectId = Require(body, "projectId");
            var owner = Require(body, "owner");
            var description = Require(body, "description");
            var state = (Str(body, "state") ?? "open").ToLowerInvariant();
            if (!States.Contains(state))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_ACTION_STATE", new { state, declared = States });
            }

            var record = await ProjectEventFunction.EnsureAsync(
                Store, projectId, ctx.CorrelationId, ctx.ReceivedUtc, ct);
            var actionId = $"act-{Guid.NewGuid():N}";
            ((JsonArray)record["actions"]!).Add(new JsonObject
            {
                ["id"] = actionId, ["owner"] = owner, ["description"] = description,
                ["state"] = state, ["recordedUtc"] = ctx.ReceivedUtc,
            });
            await Store.PutAsync(ProjectEventFunction.Kind, projectId, record, ct);
            return CanonicalOutcome.Ok("ACTION_RECORDED", new { projectId, actionId, owner, state });
        }, ct);
}
