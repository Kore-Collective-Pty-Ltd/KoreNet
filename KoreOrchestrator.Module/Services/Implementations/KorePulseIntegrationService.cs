using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KorePulseIntegrationService : FabricIntegrationBase, IKorePulseIntegrationService
{
    public KorePulseIntegrationService(
        IConfiguration configuration,
        ILogger<KorePulseIntegrationService> logger)
        : base(
            "KorePulse",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<KorePulseResponse> TriggerHealthCheckAsync(KorePulseRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: TriggerHealthCheckAsync requires real KorePulse health monitoring service");
        throw new InvalidOperationException($"Health check requires real KorePulse health monitoring service integration. No Guid.NewGuid() pulse ID generation or hardcoded metrics allowed in production. ServiceName: {request.ServiceName}");
    }

    public Task<KorePulseResponse> GetMetricsAsync(KorePulseRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: GetMetricsAsync requires real KorePulse metrics collection service");
        throw new InvalidOperationException($"Metrics retrieval requires real KorePulse metrics collection service integration. No Guid.NewGuid() pulse ID generation or hardcoded metrics allowed in production. ServiceName: {request.ServiceName}");
    }
}
