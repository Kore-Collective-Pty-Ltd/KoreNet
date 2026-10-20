using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Health;

/// <summary>Evaluates a queue health snapshot: depth, dead-letter growth and consumer liveness.</summary>
public sealed class QueueHealthFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "queue-health";

    private static readonly HealthProbe.Signal[] Signals =
    [
        new("consumersActive", "critical"),
        new("deadLetterBounded", "critical"),
        new("depthWithinLimit", "degraded"),
        new("oldestMessageWithinSla", "degraded"),
    ];

    [Function("queue-health")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/queue-health")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
            Task.FromResult(HealthProbe.Evaluate(Family, body, ctx, Signals)), ct);
}
