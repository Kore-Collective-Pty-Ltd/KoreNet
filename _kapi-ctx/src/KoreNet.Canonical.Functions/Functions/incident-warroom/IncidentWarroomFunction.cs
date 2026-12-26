using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Incident;

/// <summary>
/// Raises the warroom request for an existing open incident. The Teams channel is provisioned
/// by a human from the emitted request event - the function never creates it.
/// </summary>
public sealed class IncidentWarroomFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "incident-warroom";

    [Function("incident-warroom")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/incident-warroom")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var incidentId = Require(body, "incidentId");
            var record = await Store.GetAsync(IncidentCreateFunction.Kind, incidentId, ct)
                ?? throw new CanonicalRefusalException("INCIDENT_NOT_FOUND");
            if (record["state"]!.GetValue<string>() == "CLOSED")
            {
                return CanonicalOutcome.Refuse("INCIDENT_CLOSED", new { incidentId });
            }

            record["warroomRequestedUtc"] = ctx.ReceivedUtc;
            await Store.PutAsync(IncidentCreateFunction.Kind, incidentId, record, ct);
            await Events.PublishAsync("korenet.canonical.teams-warroom.requested", new
            {
                correlationId = ctx.CorrelationId,
                causationId = ctx.CausationId,
                incidentId,
                title = record["title"]!.GetValue<string>(),
                severity = record["severity"]!.GetValue<string>(),
                requestedUtc = ctx.ReceivedUtc,
            }, ct);

            return CanonicalOutcome.Ok("WARROOM_REQUESTED",
                new { incidentId, channelCreated = false });
        }, ct);
}
