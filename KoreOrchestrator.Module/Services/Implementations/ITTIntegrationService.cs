using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class ITTIntegrationService : FabricIntegrationBase, IITTIntegrationService
{
    public ITTIntegrationService(
        IConfiguration configuration,
        ILogger<ITTIntegrationService> logger)
        : base(
            "ITT",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<ITTResponse> ProcessITTTransactionAsync(ITTRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("ITT: Processing transaction for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("ITT_TRANSACTION_REQUESTED", request, ct);

        var response = new ITTResponse
        {
            TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "PROCESSED",
            Success = true
        };

        await PublishEventAsync("ITT_TRANSACTION_PROCESSED", response, ct);

        return response;
    }

    public async Task<ITTResponse> ValidateITTAsync(ITTRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("ITT: Validating for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("ITT_VALIDATION_REQUESTED", request, ct);

        var response = new ITTResponse
        {
            TransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "VALIDATED",
            Success = true
        };

        await PublishEventAsync("ITT_VALIDATED", response, ct);

        return response;
    }

    public async Task<ITTResponse> ValidateITTComplianceAsync(ITTRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }
}
