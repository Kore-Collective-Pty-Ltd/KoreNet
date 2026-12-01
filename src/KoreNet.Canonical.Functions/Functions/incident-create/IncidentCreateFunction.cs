using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Incident;

/// <summary>
/// Opens an incident record. CRITICAL incidents additionally emit the warroom-request event a
/// human provisions from; nothing here creates the channel.
/// </summary>
public sealed class IncidentCreateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "incident-create";

    internal const string Kind = "incident";

    private static readonly string[] Severities = ["low", "medium", "high", "critical"];

    [Function("incident-create")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/incident-create")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var title = Require(body, "title");
            var severity = Require(body, "severity").ToLowerInvariant();
            if (!Severities.Contains(severity))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_SEVERITY", new { severity, declared = Severities });
            }

            var id = $"inc-{Guid.NewGuid():N}";
            await Store.PutAsync(Kind, id, Record(id,
                ("title", title), ("severity", severity), ("state", "OPEN"),
                ("services", Arr(body, "services") ?? new System.Text.Json.Nodes.JsonArray()),
                ("correlations", new System.Text.Json.Nodes.JsonArray()),
                ("correlationId", ctx.CorrelationId), ("openedUtc", ctx.ReceivedUtc)), ct);

            if (severity == "critical")
            {
                await Events.PublishAsync("korenet.canonical.teams-warroom.requested", new
                {
                    correlationId = ctx.CorrelationId,
                    causationId = ctx.CausationId,
                    incidentId = id,
                    title,
                    severity,
                    requestedUtc = ctx.ReceivedUtc,
                }, ct);
            }

            return CanonicalOutcome.Ok("INCIDENT_OPENED",
                new { incidentId = id, severity, warroomRequested = severity == "critical" });
        }, ct);
}
