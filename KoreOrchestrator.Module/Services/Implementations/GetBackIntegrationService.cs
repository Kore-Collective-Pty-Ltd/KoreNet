using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class GetBackIntegrationService : FabricIntegrationBase, IGetBackIntegrationService
{
    public GetBackIntegrationService(
        IConfiguration configuration,
        ILogger<GetBackIntegrationService> logger)
        : base(
            "GetBack",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<GetBackResponse> InitiateGetBackAsync(GetBackRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GetBack: Initiating claim for KoreId={KoreId}, Amount={Amount} {Currency}", 
            request.KoreId, request.Amount, request.Currency);

        await PublishEventAsync("GETBACK_CLAIM_INITIATED", request, ct);

        var response = new GetBackResponse
        {
            ClaimId = $"GETBACK-{Guid.NewGuid():N}",
            Status = "INITIATED",
            Approved = false
        };

        await PublishEventAsync("GETBACK_CLAIM_INITIATED_CONFIRMED", response, ct);

        return response;
    }

    public async Task<GetBackResponse> ProcessGetBackClaimAsync(GetBackRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GetBack: Processing claim for KoreId={KoreId}", request.KoreId);

        await PublishEventAsync("GETBACK_CLAIM_PROCESSING", request, ct);

        var response = new GetBackResponse
        {
            ClaimId = request.CorrelationId,
            Status = "APPROVED",
            Approved = true
        };

        await PublishEventAsync("GETBACK_CLAIM_PROCESSED", response, ct);

        return response;
    }
}
