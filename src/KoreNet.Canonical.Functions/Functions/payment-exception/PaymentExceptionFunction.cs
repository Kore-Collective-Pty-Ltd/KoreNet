using KoreNet.Canonical.Functions.Shared;
using Microsoft.Azure.Functions.Worker;
using Microsoft.Azure.Functions.Worker.Http;

namespace KoreNet.Canonical.Functions.Trace;

/// <summary>
/// Records a payment exception and emits the alert event. Exception types are declared so
/// downstream routing is deterministic; recording an exception never touches the payment itself.
/// </summary>
public sealed class PaymentExceptionFunction(ICanonicalEventSink events, ICanonicalRecordStore store)
    : CanonicalFunctionBase(events, store)
{
    protected override string Family => "payment-exception";

    private const string Kind = "payment-exception";

    private static readonly string[] ExceptionTypes =
        ["rejected", "returned", "stuck", "duplicate-suspected", "missing-confirmation", "amount-mismatch", "other"];

    [Function("payment-exception")]
    public async Task<HttpResponseData> Run(
        [HttpTrigger(AuthorizationLevel.Function, "post", Route = "canonical/payment-exception")]
        HttpRequestData req, CancellationToken ct) =>
        await RunAsync(req, async (body, ctx) =>
        {
            var paymentId = Require(body, "paymentId");
            var exceptionType = Require(body, "exceptionType").ToLowerInvariant();
            if (!ExceptionTypes.Contains(exceptionType))
            {
                return CanonicalOutcome.Refuse("UNKNOWN_EXCEPTION_TYPE",
                    new { exceptionType, declared = ExceptionTypes });
            }

            var id = $"pex-{Guid.NewGuid():N}";
            await Store.PutAsync(Kind, id, Record(id,
                ("paymentId", paymentId), ("exceptionType", exceptionType),
                ("detail", Str(body, "detail")), ("correlationId", ctx.CorrelationId),
                ("recordedUtc", ctx.ReceivedUtc)), ct);

            return CanonicalOutcome.Ok("EXCEPTION_RECORDED", new
            {
                exceptionId = id, paymentId, exceptionType,
                paymentMutated = false,
                paymentExecutedByHandler = false,
            });
        }, ct);
}
