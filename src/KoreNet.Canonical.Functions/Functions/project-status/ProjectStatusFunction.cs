using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Project;

/// <summary>
/// Rolls the project record up into a status verdict: open high/critical risks or overdue
/// unreached milestones make it AT_RISK; a project with no record reports UNKNOWN, not green.
/// </summary>
public sealed class ProjectStatusFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "project-status";

    [Function("project-status")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/project-status")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var projectId = Require(body, "projectId");
            var record = await Store.GetAsync(ProjectEventFunction.Kind, projectId, ct);
            if (record is null)
            {
                return CanonicalOutcome.Refuse("PROJECT_NOT_FOUND", new { projectId });
            }

            var openRisks = ((JsonArray)record["risks"]!).OfType<JsonObject>()
                .Where(r => r["state"]?.GetValue<string>() == "open").ToArray();
            var severeRisks = openRisks.Count(r =>
                r["severity"]?.GetValue<string>() is "high" or "critical");
            var openIssues = ((JsonArray)record["issues"]!).OfType<JsonObject>()
                .Count(i => i["state"]?.GetValue<string>() != "closed");
            var overdueMilestones = ((JsonArray)record["milestones"]!).OfType<JsonObject>()
                .Count(m => m["state"]?.GetValue<string>() == "planned"
                    && m["dueUtc"]?.GetValue<DateTimeOffset>() < ctx.ReceivedUtc);

            var status = severeRisks > 0 || overdueMilestones > 0 ? "AT_RISK" : "ON_TRACK";
            return CanonicalOutcome.Ok("STATUS_COMPUTED", new
            {
                projectId,
                status,
                openRisks = openRisks.Length,
                severeRisks,
                openIssues,
                overdueMilestones,
                events = ((JsonArray)record["events"]!).Count,
            });
        }, ct);
}
