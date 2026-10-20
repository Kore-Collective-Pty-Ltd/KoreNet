using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Health;

/// <summary>Evaluates a node health snapshot: reachability, sync and peer count evidence.</summary>
public sealed class NodeHealthFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "node-health";

    private static readonly HealthProbe.Signal[] Signals =
    [
        new("reachable", "critical"),
        new("inSync", "critical"),
        new("peersAboveMinimum", "degraded"),
        new("diskWithinLimit", "degraded"),
    ];

    [Function("node-health")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/node-health")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
            Task.FromResult(HealthProbe.Evaluate(Family, body, ctx, Signals)), ct);
}
