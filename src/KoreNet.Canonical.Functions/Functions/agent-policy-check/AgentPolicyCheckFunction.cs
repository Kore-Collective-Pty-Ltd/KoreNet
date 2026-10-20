using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Policy check on an intended agent action. Intents that would move money, mutate production
/// state or widen authority are refused outright; everything else passes as a recorded decision.
/// </summary>
public sealed class AgentPolicyCheckFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-policy-check";

    private static readonly string[] RefusedIntents =
    [
        "execute_payment", "move_funds", "settle", "mint", "burn", "bridge", "sign",
        "deploy_production", "arm", "launch", "amend_governance", "grant_authority",
    ];

    [Function("agent-policy-check")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-policy-check")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var agentId = Require(body, "agentId");
            var intent = Require(body, "intent");
            var normalized = intent.Replace('-', '_').ToLowerInvariant();

            var refused = RefusedIntents.Any(normalized.Contains);
            return Task.FromResult(refused
                ? CanonicalOutcome.Refuse("POLICY_DENIED",
                    new { agentId, intent, rule = "state-changing or financial intents are owner-gated" })
                : CanonicalOutcome.Ok("POLICY_PASSED", new { agentId, intent }));
        }, ct);
}
