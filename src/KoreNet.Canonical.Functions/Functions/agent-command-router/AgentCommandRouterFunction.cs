using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Routes a declared agent command to the owning fleet role. The routing table is a static
/// policy surface; an undeclared command is refused rather than guessed at.
/// </summary>
public sealed class AgentCommandRouterFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-command-router";

    private static readonly IReadOnlyDictionary<string, string> Routes =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["sitrep"] = "korenet-fleet",
            ["triage"] = "bunny",
            ["incident"] = "hardkore-team",
            ["liquidity"] = "liquidity-agent",
            ["reconcile"] = "settlement-reconciliation-agent",
            ["deploy"] = "bob-the-builder",
            ["security"] = "sentinel",
            ["orchestrate"] = "orchestrator",
        };

    [Function("agent-command-router")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-command-router")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var command = Require(body, "command");
            if (!Routes.TryGetValue(command, out var role))
            {
                return Task.FromResult(CanonicalOutcome.Refuse("UNKNOWN_COMMAND",
                    new { command, declaredRoutes = Routes.Keys.ToArray() }));
            }

            return Task.FromResult(CanonicalOutcome.Ok("ROUTED",
                new { command, routeTo = role, dispatched = false }));
        }, ct);
}
