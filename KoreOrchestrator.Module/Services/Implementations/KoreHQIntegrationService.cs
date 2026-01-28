using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreHQIntegrationService : FabricIntegrationBase, IKoreHQIntegrationService
{
    public KoreHQIntegrationService(
        IConfiguration configuration,
        ILogger<KoreHQIntegrationService> logger)
        : base(
            "KoreHQ",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<KoreHQResponse> ExecuteKoreHQCommandAsync(KoreHQRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ExecuteKoreHQCommandAsync requires real KoreHQ command execution service");
        throw new InvalidOperationException($"KoreHQ command execution requires real KoreHQ command execution service. No Guid.NewGuid() command ID generation or hardcoded results allowed in production. KoreId: {request.KoreId}");
    }

    public Task<KoreHQResponse> GetKoreHQStatusAsync(KoreHQRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: GetKoreHQStatusAsync requires real KoreHQ status service");
        throw new InvalidOperationException($"KoreHQ status retrieval requires real KoreHQ status service. No hardcoded system health or command counts allowed in production. KoreId: {request.KoreId}");
    }
}
