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

    public Task<PortalResponse> UpdatePortalVisibilityAsync(PortalRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: UpdatePortalVisibilityAsync requires real Portal service integration");
        throw new InvalidOperationException($"Portal visibility update requires real Portal service integration. No Guid.NewGuid() portal ID generation allowed in production. UserId: {request.UserId}");
    }

    public Task<PortalResponse> GetPortalDataAsync(PortalRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: GetPortalDataAsync requires real Portal service integration");
        throw new InvalidOperationException($"Portal data retrieval requires real Portal service integration. No hardcoded status values allowed in production. UserId: {request.UserId}");
    }
}
