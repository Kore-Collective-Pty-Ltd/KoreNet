using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Project;

/// <summary>
/// Records a milestone with a due date and state. project-status reads these for the rollup.
/// </summary>
public sealed class ProjectMilestoneFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "project-milestone";

    private static readonly string[] States = ["planned", "reached", "missed"];

    [Function("project-milestone")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/project-milestone")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var projectId = Require(body, "projectId");
            var name = Require(body, "name");
            var state = (Str(body, "state") ?? "planned").ToLowerInvariant();
            if (!States.Contains(state))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_MILESTONE_STATE", new { state, declared = States });
            }
            if (!DateTimeOffset.TryParse(Str(body, "dueUtc"), out var dueUtc))
            {
                return CanonicalOutcome.Refuse("DUE_UTC_MISSING");
            }

            var record = await ProjectEventFunction.EnsureAsync(
                Store, projectId, ctx.CorrelationId, ctx.ReceivedUtc, ct);
            var milestoneId = $"ms-{Guid.NewGuid():N}";
            ((JsonArray)record["milestones"]!).Add(new JsonObject
            {
                ["id"] = milestoneId, ["name"] = name, ["state"] = state,
                ["dueUtc"] = dueUtc, ["recordedUtc"] = ctx.ReceivedUtc,
            });
            await Store.PutAsync(ProjectEventFunction.Kind, projectId, record, ct);
            return CanonicalOutcome.Ok("MILESTONE_RECORDED", new { projectId, milestoneId, state, dueUtc });
        }, ct);
}
