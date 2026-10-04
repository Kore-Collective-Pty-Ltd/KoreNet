using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Appends an agent action to the audit stream. The audit record is the point; the function
/// asserts nothing about whether the action itself occurred.
/// </summary>
public sealed class AgentAuditFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-audit";

    private const string Kind = "agent-audit";

    [Function("agent-audit")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-audit")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var agentId = Require(body, "agentId");
            var action = Require(body, "action");
            var id = $"audit-{Guid.NewGuid():N}";

            await Store.PutAsync(Kind, id, Record(id,
                ("agentId", agentId), ("action", action),
                ("outcome", Str(body, "outcome") ?? "recorded"),
                ("correlationId", ctx.CorrelationId), ("causationId", ctx.CausationId),
                ("recordedUtc", ctx.ReceivedUtc)), ct);

            return CanonicalOutcome.Ok("AUDIT_RECORDED", new { auditId = id, agentId, action });
        }, ct);
}
