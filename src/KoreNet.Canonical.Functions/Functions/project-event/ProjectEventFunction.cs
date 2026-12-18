using System.Text.Json.Nodes;
using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Project;

/// <summary>
/// Appends a lifecycle event to a project record, creating the record on first touch. Events
/// are the ledger other project-* functions roll up.
/// </summary>
public sealed class ProjectEventFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "project-event";

    internal const string Kind = "project";

    internal static async Task<JsonObject> EnsureAsync(
        ICanonicalRecordStore store, string projectId, string correlationId,
        DateTimeOffset atUtc, CancellationToken ct)
    {
        var record = await store.GetAsync(Kind, projectId, ct)
            ?? new JsonObject
            {
                ["id"] = projectId,
                ["events"] = new JsonArray(),
                ["risks"] = new JsonArray(),
                ["issues"] = new JsonArray(),
                ["milestones"] = new JsonArray(),
                ["actions"] = new JsonArray(),
                ["dependencies"] = new JsonArray(),
                ["createdUtc"] = atUtc,
            };
        ((JsonArray)record["events"]!).Add(new JsonObject
        {
            ["atUtc"] = atUtc, ["correlationId"] = correlationId,
        });
        return record;
    }

    [Function("project-event")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/project-event")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var projectId = Require(body, "projectId");
            var eventType = Require(body, "eventType");
            var record = await EnsureAsync(Store, projectId, ctx.CorrelationId, ctx.ReceivedUtc, ct);
            var events = (JsonArray)record["events"]!;
            ((JsonObject)events[^1]!)["event"] = eventType;
            ((JsonObject)events[^1]!)["detail"] = Str(body, "detail");
            await Store.PutAsync(Kind, projectId, record, ct);
            return CanonicalOutcome.Ok("PROJECT_EVENT_RECORDED",
                new { projectId, eventType, eventCount = events.Count });
        }, ct);
}
