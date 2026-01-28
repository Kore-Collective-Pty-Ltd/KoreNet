using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreNowIntegrationService : FabricIntegrationBase, IKoreNowIntegrationService
{
    public KoreNowIntegrationService(
        IConfiguration configuration,
        ILogger<KoreNowIntegrationService> logger)
        : base(
            "KoreNow",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<KoreNowResponse> ProcessRealTimeTransactionAsync(KoreNowRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ProcessRealTimeTransactionAsync requires real KoreNow real-time transaction service");
        throw new InvalidOperationException($"Real-time transaction processing requires real KoreNow real-time transaction service. No Guid.NewGuid() transaction ID generation or hardcoded processing times allowed in production. KoreId: {request.KoreId}");
    }

    public Task<KoreNowResponse> GetRealTimeStatusAsync(KoreNowRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: GetRealTimeStatusAsync requires real KoreNow status service");
        throw new InvalidOperationException($"Real-time status retrieval requires real KoreNow status service. No hardcoded status or processing times allowed in production. CorrelationId: {request.CorrelationId}");
    }
}
