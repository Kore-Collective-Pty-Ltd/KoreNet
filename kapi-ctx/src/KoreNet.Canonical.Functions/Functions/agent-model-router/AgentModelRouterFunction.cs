using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Agent;

/// <summary>
/// Deterministic model routing: task class + risk select the declared model route. An undeclared
/// task class falls to the default cheap route; a CRITICAL risk refuses - routing a high-risk
/// task needs a human, not a rule.
/// </summary>
public sealed class AgentModelRouterFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "agent-model-router";

    private static readonly IReadOnlyDictionary<string, string> TaskRoutes =
        new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase)
        {
            ["triage"] = "fast-classifier",
            ["summarize"] = "fast-classifier",
            ["code"] = "code-model",
            ["analysis"] = "reasoning-model",
            ["compliance"] = "reasoning-model",
        };

    private const string DefaultModel = "fast-classifier";

    [Function("agent-model-router")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/agent-model-router")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
        {
            var taskClass = Require(body, "taskClass");
            var risk = Str(body, "risk") ?? "low";
            if (string.Equals(risk, "critical", StringComparison.OrdinalIgnoreCase))
            {
                return Task.FromResult(CanonicalOutcome.Refuse("RISK_REQUIRES_HUMAN_ROUTE",
                    new { taskClass, risk }));
            }

            var model = TaskRoutes.TryGetValue(taskClass, out var route) ? route : DefaultModel;
            return Task.FromResult(CanonicalOutcome.Ok("MODEL_ROUTED",
                new { taskClass, risk, model, invoked = false }));
        }, ct);
}
