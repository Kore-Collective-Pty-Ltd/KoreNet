using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Project;

/// <summary>
/// Records a dependency edge between projects. A self-dependency is refused - it would make the
/// rollup meaningless.
/// </summary>
public sealed class ProjectDependencyFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "project-dependency";

    [Function("project-dependency")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/project-dependency")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var projectId = Require(body, "projectId");
            var dependsOn = Require(body, "dependsOn");
            if (string.Equals(projectId, dependsOn, StringComparison.OrdinalIgnoreCase))
            {
                return CanonicalOutcome.Refuse("SELF_DEPENDENCY", new { projectId });
            }

            var record = await ProjectEventFunction.EnsureAsync(
                Store, projectId, ctx.CorrelationId, ctx.ReceivedUtc, ct);
            var dependencies = (JsonArray)record["dependencies"]!;
            var duplicate = dependencies.OfType<JsonObject>()
                .Any(d => d["dependsOn"]?.GetValue<string>() == dependsOn);
            if (duplicate)
            {
                return CanonicalOutcome.Ok("DEPENDENCY_ALREADY_RECORDED", new { projectId, dependsOn });
            }

            dependencies.Add(new JsonObject
            {
                ["dependsOn"] = dependsOn, ["recordedUtc"] = ctx.ReceivedUtc,
            });
            await Store.PutAsync(ProjectEventFunction.Kind, projectId, record, ct);
            return CanonicalOutcome.Ok("DEPENDENCY_RECORDED", new { projectId, dependsOn });
        }, ct);
}
