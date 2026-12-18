using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Builds the context envelope a fleet agent would operate under: identity posture, correlation,
/// requested task and declared scope. It builds context only - no agent is invoked.
/// </summary>
public sealed class AgentContextBuilderFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-context-builder";

    [Function("agent-context-builder")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-context-builder")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var agentId = Require(body, "agentId");
            var task = Require(body, "task");
            var scope = Arr(body, "scope")?.Select(n => n?.GetValue<string>()).Where(s => s is not null).ToArray()
                ?? [];

            return Task.FromResult(CanonicalOutcome.Ok("CONTEXT_BUILT", new
            {
                agentId,
                task,
                scope,
                posture = "quantum-sovereign",
                bypassesStateChangeGate = false,
                correlationId = ctx.CorrelationId,
                assembledUtc = ctx.ReceivedUtc,
            }));
        }, ct);
}
