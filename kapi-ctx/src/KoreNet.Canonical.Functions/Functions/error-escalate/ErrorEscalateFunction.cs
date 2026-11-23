using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Errors;

/// <summary>
/// Raises a recorded error's severity one step at a time - a jump straight to critical would
/// silently erase the intervening triage windows. Emits the escalation event.
/// </summary>
public sealed class ErrorEscalateFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "error-escalate";

    private static readonly string[] Ladder = ["info", "low", "medium", "high", "critical"];

    [Function("error-escalate")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/error-escalate")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var fingerprint = Require(body, "fingerprint");
            var reason = Require(body, "reason");
            var record = await Store.GetAsync(ErrorNormalizeFunction.Kind, fingerprint, ct)
                ?? throw new CanonicalRefusalException("ERROR_NOT_FOUND");

            var current = record["severity"]!.GetValue<string>();
            var index = Array.IndexOf(Ladder, current);
            if (index < 0 || index == Ladder.Length - 1)
            {
                return CanonicalOutcome.Refuse("SEVERITY_AT_CEILING", new { fingerprint, severity = current });
            }

            var raised = Ladder[index + 1];
            record["severity"] = raised;
            record["escalationReason"] = reason;
            record["escalatedUtc"] = ctx.ReceivedUtc;
            await Store.PutAsync(ErrorNormalizeFunction.Kind, fingerprint, record, ct);
            return CanonicalOutcome.Ok("ERROR_ESCALATED",
                new { fingerprint, from = current, to = raised, reason });
        }, ct);
}
