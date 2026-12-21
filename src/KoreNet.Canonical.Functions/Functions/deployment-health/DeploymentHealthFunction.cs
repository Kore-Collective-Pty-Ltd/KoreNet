using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Health;

/// <summary>
/// Evaluates a deployment health snapshot: rollout completion, replica readiness and
/// post-deploy error evidence. Read-only - the function deploys nothing.
/// </summary>
public sealed class DeploymentHealthFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "deployment-health";

    private static readonly HealthProbe.Signal[] Signals =
    [
        new("rolloutComplete", "critical"),
        new("replicasReady", "critical"),
        new("noCrashLoop", "critical"),
        new("postDeployErrorsClear", "degraded"),
    ];

    [Function("deployment-health")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/deployment-health")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
            Task.FromResult(HealthProbe.Evaluate(Family, body, ctx, Signals)), ct);
}
