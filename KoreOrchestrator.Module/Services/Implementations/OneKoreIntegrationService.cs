using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class OneKoreIntegrationService : FabricIntegrationBase, IOneKoreIntegrationService
{
    public OneKoreIntegrationService(
        IConfiguration configuration,
        ILogger<OneKoreIntegrationService> logger)
        : base(
            "OneKore",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<OneKoreResponse> ProcessOneKoreTransactionAsync(OneKoreRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ProcessOneKoreTransactionAsync requires real OneKore transaction processing service");
        throw new InvalidOperationException($"OneKore transaction processing requires real OneKore transaction processing service. No Guid.NewGuid() transaction ID generation or hardcoded status allowed in production. KoreId: {request.KoreId}");
    }

    public Task<OneKoreResponse> SyncOneKoreDataAsync(OneKoreRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: SyncOneKoreDataAsync requires real OneKore data synchronization service");
        throw new InvalidOperationException($"OneKore data synchronization requires real OneKore data synchronization service. No Guid.NewGuid() transaction ID generation or hardcoded status allowed in production. KoreId: {request.KoreId}");
    }
}
