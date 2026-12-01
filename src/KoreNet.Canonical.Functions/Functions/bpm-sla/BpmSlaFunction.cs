using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Bpm;

/// <summary>
/// Reports whether a case is within its declared SLA window. The verdict is computed from the
/// recorded timestamps; it never rewrites the case.
/// </summary>
public sealed class BpmSlaFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "bpm-sla";

    [Function("bpm-sla")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/bpm-sla")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var caseId = Require(body, "caseId");
            var record = await Store.GetAsync(BpmCreateFunction.Kind, caseId, ct)
                ?? throw new CanonicalRefusalException("CASE_NOT_FOUND");

            var createdUtc = record["createdUtc"]!.GetValue<DateTimeOffset>();
            var deadline = createdUtc.AddHours(record["slaHours"]!.GetValue<int>());
            var breached = ctx.ReceivedUtc > deadline
                && record["state"]!.GetValue<string>() is not ("COMPLETED" or "CANCELLED");

            return CanonicalOutcome.Ok(breached ? "SLA_BREACHED" : "WITHIN_SLA", new
            {
                caseId,
                state = record["state"]!.GetValue<string>(),
                deadlineUtc = deadline,
                remaining = deadline - ctx.ReceivedUtc,
            });
        }, ct);
}
