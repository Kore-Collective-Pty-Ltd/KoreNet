using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Trace;

/// <summary>
/// Records a settlement exception and emits the alert event. Recording an exception never
/// touches the settlement.
/// </summary>
public sealed class SettlementExceptionFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "settlement-exception";

    private const string Kind = "settlement-exception";

    private static readonly string[] ExceptionTypes =
        ["unmatched", "partial", "reversed-reported", "missing-confirmation", "cutoff-missed", "other"];

    [Function("settlement-exception")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/settlement-exception")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var settlementId = Require(body, "settlementId");
            var exceptionType = Require(body, "exceptionType").ToLowerInvariant();
            if (!ExceptionTypes.Contains(exceptionType))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_EXCEPTION_TYPE",
                    new { exceptionType, declared = ExceptionTypes });
            }

            var id = $"sex-{Guid.NewGuid():N}";
            await Store.PutAsync(Kind, id, Record(id,
                ("settlementId", settlementId), ("exceptionType", exceptionType),
                ("detail", Str(body, "detail")), ("correlationId", ctx.CorrelationId),
                ("recordedUtc", ctx.ReceivedUtc)), ct);

            return CanonicalOutcome.Ok("EXCEPTION_RECORDED", new
            {
                exceptionId = id, settlementId, exceptionType,
                settlementMutated = false,
                settlementExecutedByHandler = false,
            });
        }, ct);
}
