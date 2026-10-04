using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Health;

/// <summary>Evaluates a service health snapshot: readiness, dependency and error-rate evidence.</summary>
public sealed class ServiceHealthFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "service-health";

    private static readonly HealthProbe.Signal[] Signals =
    [
        new("ready", "critical"),
        new("dependenciesReachable", "critical"),
        new("errorRateWithinLimit", "degraded"),
        new("latencyWithinSlo", "degraded"),
    ];

    [Function("service-health")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/service-health")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
            Task.FromResult(HealthProbe.Evaluate(Family, body, ctx, Signals)), ct);
}
