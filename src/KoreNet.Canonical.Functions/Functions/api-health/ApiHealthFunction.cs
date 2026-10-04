using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Health;

/// <summary>Evaluates an API health snapshot: reachability, auth and response-time evidence.</summary>
public sealed class ApiHealthFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "api-health";

    private static readonly HealthProbe.Signal[] Signals =
    [
        new("reachable", "critical"),
        new("authEnforced", "critical"),
        new("errorRateWithinLimit", "degraded"),
        new("latencyWithinSlo", "degraded"),
    ];

    [Function("api-health")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/api-health")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
            Task.FromResult(HealthProbe.Evaluate(Family, body, ctx, Signals)), ct);
}
