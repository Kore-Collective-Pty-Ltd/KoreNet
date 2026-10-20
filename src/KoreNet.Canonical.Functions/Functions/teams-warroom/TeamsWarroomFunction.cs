using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Teams;

/// <summary>
/// Records a warroom request for an incident. A human provisions the Teams channel; the function
/// raises the auditable request and emits the event that triggers it.
/// </summary>
public sealed class TeamsWarroomFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "teams-warroom";

    private const string Kind = "warroom";

    [Function("teams-warroom")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/teams-warroom")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var incidentId = Require(body, "incidentId");
            var title = Require(body, "title");
            var requestedBy = Require(body, "requestedBy");

            var existing = await Store.GetAsync(Kind, incidentId, ct);
            if (existing is not null
                && string.Equals(existing["state"]?.GetValue<string>(), "requested", StringComparison.OrdinalIgnoreCase))
            {
                return CanonicalOutcome.Ok("WARROOM_ALREADY_REQUESTED",
                    new { incidentId, warroomId = existing["id"]!.GetValue<string>() });
            }

            var record = Record(incidentId,
                ("incidentId", incidentId), ("title", title), ("requestedBy", requestedBy),
                ("state", "requested"), ("correlationId", ctx.CorrelationId),
                ("requestedUtc", ctx.ReceivedUtc));
            await Store.PutAsync(Kind, incidentId, record, ct);

            return CanonicalOutcome.Ok("WARROOM_REQUESTED", new
            {
                incidentId,
                title,
                provisioning = "human-operator",
                channelCreated = false,
            });
        }, ct);
}
