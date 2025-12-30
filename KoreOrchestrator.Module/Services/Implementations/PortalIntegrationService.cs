using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class PortalIntegrationService : FabricIntegrationBase, IPortalIntegrationService
{
    public PortalIntegrationService(
        IConfiguration configuration,
        ILogger<PortalIntegrationService> logger)
        : base(
            "Portal",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<PortalResponse> UpdatePortalVisibilityAsync(PortalRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Portal: Updating visibility for UserId={UserId}, Type={PortalType}", 
            request.UserId, request.PortalType);

        await PublishEventAsync("PORTAL_VISIBILITY_UPDATE_REQUESTED", request, ct);

        var response = new PortalResponse
        {
            PortalId = $"PORTAL-{Guid.NewGuid():N}",
            Status = "UPDATED",
            Success = true
        };

        await PublishEventAsync("PORTAL_VISIBILITY_UPDATED", response, ct);

        return response;
    }

    public async Task<PortalResponse> GetPortalDataAsync(PortalRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Portal: Getting data for UserId={UserId}", request.UserId);

        var response = new PortalResponse
        {
            PortalId = request.CorrelationId,
            Status = "RETRIEVED",
            Success = true
        };

        return response;
    }
}
