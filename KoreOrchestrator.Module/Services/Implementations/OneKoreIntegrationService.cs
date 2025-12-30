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

    public async Task<OneKoreResponse> ProcessOneKoreTransactionAsync(OneKoreRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("OneKore: Processing transaction for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("ONEKORE_TRANSACTION_REQUESTED", request, ct);

        var response = new OneKoreResponse
        {
            TransactionId = $"ONEKORE-{Guid.NewGuid():N}",
            Status = "PROCESSED",
            Success = true
        };

        await PublishEventAsync("ONEKORE_TRANSACTION_PROCESSED", response, ct);

        return response;
    }

    public async Task<OneKoreResponse> SyncOneKoreDataAsync(OneKoreRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("OneKore: Syncing data for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("ONEKORE_SYNC_REQUESTED", request, ct);

        var response = new OneKoreResponse
        {
            TransactionId = $"ONEKORE-SYNC-{Guid.NewGuid():N}",
            Status = "SYNCED",
            Success = true
        };

        await PublishEventAsync("ONEKORE_DATA_SYNCED", response, ct);

        return response;
    }
}
