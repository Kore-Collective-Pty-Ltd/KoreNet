using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Project;

/// <summary>
/// Records or closes a project issue. An issue with an existing id is updated to the supplied
/// state; a new one is appended open.
/// </summary>
public sealed class ProjectIssueFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "project-issue";

    private static readonly string[] States = ["open", "in-progress", "closed"];

    [Function("project-issue")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/project-issue")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var projectId = Require(body, "projectId");
            var title = Require(body, "title");
            var state = (Str(body, "state") ?? "open").ToLowerInvariant();
            if (!States.Contains(state))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_ISSUE_STATE", new { state, declared = States });
            }

            var record = await ProjectEventFunction.EnsureAsync(
                Store, projectId, ctx.CorrelationId, ctx.ReceivedUtc, ct);
            var issues = (JsonArray)record["issues"]!;
            var issueId = Str(body, "issueId");
            var existing = issues.OfType<JsonObject>()
                .FirstOrDefault(i => i["id"]?.GetValue<string>() == issueId);
            if (existing is not null)
            {
                existing["state"] = state;
                existing["updatedUtc"] = ctx.ReceivedUtc;
            }
            else
            {
                issueId = $"issue-{Guid.NewGuid():N}";
                issues.Add(new JsonObject
                {
                    ["id"] = issueId, ["title"] = title, ["state"] = state,
                    ["openedUtc"] = ctx.ReceivedUtc,
                });
            }

            await Store.PutAsync(ProjectEventFunction.Kind, projectId, record, ct);
            return CanonicalOutcome.Ok("ISSUE_RECORDED", new { projectId, issueId, state });
        }, ct);
}
