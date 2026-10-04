using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Records a quarantine decision on an agent. Quarantine here means entitlement-check refuses
/// the agent until the record is cleared by a named operator - the function writes the record,
/// it does not reach into the agent's runtime.
/// </summary>
public sealed class AgentQuarantineFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-quarantine";

    private const string Kind = "agent-quarantine";

    [Function("agent-quarantine")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-quarantine")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var agentId = Require(body, "agentId");
            var reason = Require(body, "reason");
            var actor = Require(body, "actor");
            var release = string.Equals(Str(body, "op"), "release", StringComparison.OrdinalIgnoreCase);

            // A quarantined agent cannot release itself.
            if (release && string.Equals(actor, agentId, StringComparison.OrdinalIgnoreCase))
            {
                return CanonicalOutcome.Refuse("SELF_RELEASE_DENIED", new { agentId });
            }

            var record = Record(agentId,
                ("agentId", agentId),
                ("state", release ? "released" : "quarantined"),
                ("reason", reason), ("actor", actor),
                ("correlationId", ctx.CorrelationId), ("recordedUtc", ctx.ReceivedUtc));
            await Store.PutAsync(Kind, agentId, record, ct);

            return CanonicalOutcome.Ok(release ? "QUARANTINE_RELEASED" : "AGENT_QUARANTINED",
                new { agentId, state = record["state"]!.GetValue<string>(), reason });
        }, ct);
}
