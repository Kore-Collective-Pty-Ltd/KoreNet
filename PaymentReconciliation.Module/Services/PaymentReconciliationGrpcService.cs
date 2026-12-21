using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace PaymentReconciliation.Module.Services;

public class PaymentReconciliationGrpcService : global::PaymentReconciliation.Module.PaymentReconciliationService.PaymentReconciliationServiceBase
{
    private readonly IPaymentReconciliationService _service;
    private readonly ILogger<PaymentReconciliationGrpcService> _logger;

    public PaymentReconciliationGrpcService(IPaymentReconciliationService service, ILogger<PaymentReconciliationGrpcService> logger)
    {
        _service = service;
        _logger = logger;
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
