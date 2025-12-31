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

    public async Task<KoreNowResponse> ProcessRealTimeTransactionAsync(KoreNowRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreNow: Processing real-time transaction for KoreId={KoreId}, Amount={Amount} {Currency}", 
            request.KoreId, request.Amount, request.Currency);

        await PublishEventAsync("KORENOW_REALTIME_TRANSACTION_REQUESTED", request, ct);

        var response = new KoreNowResponse
        {
            TransactionId = $"KORENOW-{Guid.NewGuid():N}",
            Status = "PROCESSED",
            ProcessingTimeMs = 125,
            Success = true
        };

        await PublishEventAsync("KORENOW_REALTIME_TRANSACTION_PROCESSED", response, ct);

        return response;
    }

    public async Task<KoreNowResponse> GetRealTimeStatusAsync(KoreNowRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreNow: Getting real-time status for transaction {CorrelationId}", request.CorrelationId);

        var response = new KoreNowResponse
        {
            TransactionId = request.CorrelationId,
            Status = "COMPLETED",
            ProcessingTimeMs = 125,
            Success = true
        };

        return response;
    }
}
