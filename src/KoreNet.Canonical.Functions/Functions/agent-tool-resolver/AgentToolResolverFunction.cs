using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Resolves whether a named tool is on an agent's declared allowlist. The allowlist is static
/// policy; a tool absent from it resolves to a refusal, not a guess.
/// </summary>
public sealed class AgentToolResolverFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-tool-resolver";

    private static readonly IReadOnlyDictionary<string, string[]> ToolAllowlist =
        new Dictionary<string, string[]>(StringComparer.OrdinalIgnoreCase)
        {
            ["*"] = ["read-events", "read-ledger", "emit-event", "teams-alert"],
            ["sentinel"] = ["read-events", "emit-event", "teams-alert", "krpt-dispatch"],
            ["liquidity-agent"] = ["read-events", "read-liquidity", "emit-event", "propose-rebalance"],
        };

    [Function("agent-tool-resolver")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-tool-resolver")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var agentId = Require(body, "agentId");
            var tool = Require(body, "tool");

            var allowed = (ToolAllowlist.TryGetValue(agentId, out var tools) ? tools : ToolAllowlist["*"])
                .Contains(tool, StringComparer.OrdinalIgnoreCase);
            return Task.FromResult(allowed
                ? CanonicalOutcome.Ok("TOOL_RESOLVED", new { agentId, tool, entitlement = "declared" })
                : CanonicalOutcome.Refuse("TOOL_NOT_ENTITLED", new { agentId, tool }));
        }, ct);
}
