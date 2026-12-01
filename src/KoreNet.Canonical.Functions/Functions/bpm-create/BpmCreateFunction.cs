using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Bpm;

/// <summary>
/// Creates a BPM case. Process types are declared; an undeclared type is refused rather than
/// silently routed to a default workflow.
/// </summary>
public sealed class BpmCreateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "bpm-create";

    internal const string Kind = "bpm-case";

    internal static readonly IReadOnlyDictionary<string, (string Queue, int SlaHours)> Processes =
        new Dictionary<string, (string, int)>(StringComparer.OrdinalIgnoreCase)
        {
            ["support"] = ("ops-triage", 24),
            ["reconciliation-break"] = ("recon-desk", 8),
            ["onboarding"] = ("onboarding-team", 72),
            ["incident-followup"] = ("post-incident", 48),
            ["evidence-request"] = ("compliance", 120),
        };

    internal static readonly IReadOnlyDictionary<string, string[]> Transitions =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["OPEN"] = ["ROUTED", "CANCELLED"],
            ["ROUTED"] = ["IN_PROGRESS", "ESCALATED", "CANCELLED"],
            ["IN_PROGRESS"] = ["ESCALATED", "COMPLETED", "CANCELLED"],
            ["ESCALATED"] = ["IN_PROGRESS", "CANCELLED"],
            ["COMPLETED"] = [],
            ["CANCELLED"] = [],
        };

    [Function("bpm-create")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/bpm-create")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var processType = Require(body, "processType").ToLowerInvariant();
            if (!Processes.TryGetValue(processType, out var profile))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_PROCESS",
                    new { processType, declared = Processes.Keys.ToArray() });
            }

            var subject = Require(body, "subject");
            var requestedBy = Require(body, "requestedBy");
            var id = $"case-{Guid.NewGuid():N}";
            await Store.PutAsync(Kind, id, Record(id,
                ("processType", processType), ("subject", subject), ("requestedBy", requestedBy),
                ("state", "OPEN"), ("queue", (string?)null),
                ("tasks", new System.Text.Json.Nodes.JsonArray()),
                ("events", new System.Text.Json.Nodes.JsonArray
                {
                    new System.Text.Json.Nodes.JsonObject
                    {
                        ["atUtc"] = ctx.ReceivedUtc, ["event"] = "created",
                        ["correlationId"] = ctx.CorrelationId,
                    },
                }),
                ("slaHours", profile.SlaHours), ("createdUtc", ctx.ReceivedUtc)), ct);

            return CanonicalOutcome.Ok("CASE_CREATED", new { caseId = id, processType, state = "OPEN" });
        }, ct);
}
