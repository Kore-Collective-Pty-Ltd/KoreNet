using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Accumulates reported token usage per agent. Metering observes; it does not bill, throttle
/// or cut off an agent.
/// </summary>
public sealed class AgentCostMeterFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-cost-meter";

    private const string Kind = "agent-cost";

    [Function("agent-cost-meter")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-cost-meter")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var agentId = Require(body, "agentId");
            var inputTokens = body["inputTokens"]?.GetValue<long>() ?? 0;
            var outputTokens = body["outputTokens"]?.GetValue<long>() ?? 0;
            if (inputTokens < 0 || outputTokens < 0)
            {
                return CanonicalOutcome.Refuse("NEGATIVE_USAGE");
            }

            var record = await Store.GetAsync(Kind, agentId, ct)
                ?? Record(agentId, ("agentId", agentId), ("inputTokens", 0L), ("outputTokens", 0L),
                    ("calls", 0L));
            var totalIn = record["inputTokens"]!.GetValue<long>() + inputTokens;
            var totalOut = record["outputTokens"]!.GetValue<long>() + outputTokens;
            var calls = record["calls"]!.GetValue<long>() + 1;
            record["inputTokens"] = totalIn;
            record["outputTokens"] = totalOut;
            record["calls"] = calls;
            record["lastMeteredUtc"] = ctx.ReceivedUtc;
            await Store.PutAsync(Kind, agentId, record, ct);

            return CanonicalOutcome.Ok("USAGE_METERED",
                new { agentId, inputTokens = totalIn, outputTokens = totalOut, calls });
        }, ct);
}
