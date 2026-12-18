using PaymentReconciliation.Module.Services;

namespace PaymentReconciliation.Module;

public static class PaymentReconciliationHealthEndpoints
{
    public static IEndpointRouteBuilder MapPaymentReconciliationHealth(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/health/live", () => Results.Ok(new
        {
            status = "live",
            module = "PaymentReconciliation"
        }));

        endpoints.MapGet("/health", CheckReadinessAsync);
        endpoints.MapGet("/health/ready", CheckReadinessAsync);

        return endpoints;
    }

    private static async Task<IResult> CheckReadinessAsync(
        IPaymentReconciliationBackendReadiness backendReadiness,
        CancellationToken cancellationToken)
    {
        var result = await backendReadiness.CheckAsync(cancellationToken);
        var payload = new
        {
            status = result.IsReady ? "ready" : "unavailable",
            module = "PaymentReconciliation",
            backend = result.Reason
        };

        return result.IsReady
            ? Results.Ok(payload)
            : Results.Json(payload, statusCode: StatusCodes.Status503ServiceUnavailable);
    }
}