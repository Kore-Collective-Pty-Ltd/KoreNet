using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Project;

/// <summary>
/// Records a project risk. Severities are declared; an undeclared severity is refused so rollups
/// stay meaningful.
/// </summary>
public sealed class ProjectRiskFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "project-risk";

    private static readonly string[] Severities = ["low", "medium", "high", "critical"];

    [Function("project-risk")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/project-risk")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var projectId = Require(body, "projectId");
            var severity = Require(body, "severity").ToLowerInvariant();
            if (!Severities.Contains(severity))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_SEVERITY", new { severity, declared = Severities });
            }

            var description = Require(body, "description");
            var record = await ProjectEventFunction.EnsureAsync(
                Store, projectId, ctx.CorrelationId, ctx.ReceivedUtc, ct);
            var riskId = $"risk-{Guid.NewGuid():N}";
            ((JsonArray)record["risks"]!).Add(new JsonObject
            {
                ["id"] = riskId, ["severity"] = severity, ["description"] = description,
                ["state"] = "open", ["raisedUtc"] = ctx.ReceivedUtc,
            });
            await Store.PutAsync(ProjectEventFunction.Kind, projectId, record, ct);
            return CanonicalOutcome.Ok("RISK_RECORDED", new { projectId, riskId, severity });
        }, ct);
}
