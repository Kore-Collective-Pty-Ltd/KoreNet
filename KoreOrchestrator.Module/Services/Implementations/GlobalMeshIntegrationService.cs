using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class GlobalMeshIntegrationService : FabricIntegrationBase, IGlobalMeshIntegrationService
{
    public GlobalMeshIntegrationService(
        IConfiguration configuration,
        ILogger<GlobalMeshIntegrationService> logger)
        : base(
            "GlobalMesh",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<GlobalMeshResponse> SyncGlobalDataAsync(GlobalMeshRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GlobalMesh: Syncing global data for Type={SyncType}", request.SyncType);

        await PublishEventAsync("GLOBALMESH_SYNC_REQUESTED", request, ct);

        var response = new GlobalMeshResponse
        {
            SyncId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "SYNCED",
            NodesSync = 150,
            DataSizeBytes = 1024000
        };

        await PublishEventAsync("GLOBALMESH_DATA_SYNCED", response, ct);

        return response;
    }

    public async Task<GlobalMeshResponse> GetGlobalMeshStatusAsync(GlobalMeshRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("GlobalMesh: Getting global mesh status");

        var response = new GlobalMeshResponse
        {
            SyncId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
            Status = "OPERATIONAL",
            NodesSync = 150,
            DataSizeBytes = 0
        };

        return response;
    }

    public async Task<GlobalMeshResponse> GetGlobalStatusAsync(GlobalMeshRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }
}
