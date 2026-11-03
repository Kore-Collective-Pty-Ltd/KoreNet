using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Health;

/// <summary>
/// Evaluates a bank-rail health snapshot. Reachability and certificate validity are critical;
/// statement freshness degrades. Read-only - no rail is contacted.
/// </summary>
public sealed class BankHealthFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "bank-health";

    private static readonly HealthProbe.Signal[] Signals =
    [
        new("channelReachable", "critical"),
        new("certificateValid", "critical"),
        new("statementFresh", "degraded"),
        new("ackWithinSla", "degraded"),
    ];

    [Function("bank-health")]
    public Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/bank-health")]
        HttpRequestData req, CancellationToken ct) =>
        RunAsync(req, (body, ctx) =>
            Task.FromResult(HealthProbe.Evaluate(Family, body, ctx, Signals)), ct);
}
