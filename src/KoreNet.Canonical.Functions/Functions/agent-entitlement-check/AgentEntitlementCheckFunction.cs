using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Entitlement check for agent actions: deny by default, honour quarantine records written by
/// agent-quarantine, and never treat an allowlist hit as permission to change state.
/// </summary>
public sealed class AgentEntitlementCheckFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-entitlement-check";

    private const string QuarantineKind = "agent-quarantine";

    /// <summary>Declared non-financial capability grants. Financial/mutating intents are never listed.</summary>
    private static readonly IReadOnlyDictionary<string, string[]> Entitlements =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["*"] = ["observe", "plan", "report", "alert", "validate", "reconcile"],
            ["ops"] = ["observe", "plan", "report", "alert", "triage", "remediate-workload"],
            ["treasury-ops"] = ["observe", "report", "reconcile", "monitor"],
        };

    [Function("agent-entitlement-check")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-entitlement-check")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var agentId = Require(body, "agentId");
            var action = Require(body, "action");

            var quarantine = await Store.GetAsync(QuarantineKind, agentId, ct);
            if (quarantine is not null && string.Equals(quarantine["state"]?.GetValue<string>(), "quarantined", StringComparison.OrdinalIgnoreCase))
            {
                return CanonicalOutcome.Refuse("AGENT_QUARANTINED",
                    new { agentId, action, reason = quarantine["reason"]?.GetValue<string>() });
            }

            var allowed = (Entitlements.TryGetValue(agentId, out var grants) ? grants : Entitlements["*"])
                .Contains(action, StringComparer.OrdinalIgnoreCase);
            return allowed
                ? CanonicalOutcome.Ok("ENTITLED", new { agentId, action, granted = "observe-tier", stateChanging = false })
                : CanonicalOutcome.Refuse("NOT_ENTITLED", new { agentId, action });
        }, ct);
}
