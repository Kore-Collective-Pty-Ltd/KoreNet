using Grpc.Core;

namespace PaymentReconciliation.Module.Services;

public class PaymentReconciliationGrpcService : global::PaymentReconciliation.Module.PaymentReconciliationService.PaymentReconciliationServiceBase
{
    private readonly IPaymentReconciliationService _service;

    public PaymentReconciliationGrpcService(IPaymentReconciliationService service)
    {
        _service = service;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }
}
