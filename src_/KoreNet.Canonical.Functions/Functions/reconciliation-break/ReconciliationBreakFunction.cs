using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Recon;

/// <summary>
/// Opens a reconciliation break explicitly - a mismatch a caller already knows about. Breaks
/// stay OPEN until reconciliation-resolve closes them under an approval reference.
/// </summary>
public sealed class ReconciliationBreakFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "reconciliation-break";

    [Function("reconciliation-break")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/reconciliation-break")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var reason = Require(body, "reason");
            var subject = Require(body, "subjectId");
            var id = $"recon-{Guid.NewGuid():N}";
            await Store.PutAsync(ReconciliationMatchFunction.BreakKind, id, Record(id,
                ("state", "OPEN"), ("reason", reason), ("subjectId", subject),
                ("correlationId", ctx.CorrelationId), ("recordedUtc", ctx.ReceivedUtc)), ct);
            return CanonicalOutcome.Ok("BREAK_RECORDED", new { reconId = id, subject });
        }, ct);
}
