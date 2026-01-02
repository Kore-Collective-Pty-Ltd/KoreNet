using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class WatchdogIntegrationService : FabricIntegrationBase, IWatchdogIntegrationService
{
    public WatchdogIntegrationService(
        IConfiguration configuration,
        ILogger<WatchdogIntegrationService> logger)
        : base(
            "Watchdog",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public Task<WatchdogResponse> MonitorSystemAsync(WatchdogRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: MonitorSystemAsync requires real Watchdog monitoring service");
        throw new InvalidOperationException($"System monitoring requires real Watchdog monitoring service. No Guid.NewGuid() monitor ID generation or hardcoded health status allowed in production. MonitorType: {request.MonitorType}");
    }

    public Task<WatchdogResponse> GetAlertsAsync(WatchdogRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: GetAlertsAsync requires real Watchdog alert retrieval service");
        throw new InvalidOperationException($"Alert retrieval requires real Watchdog alert retrieval service. No hardcoded health status or empty alert lists allowed in production. CorrelationId: {request.CorrelationId}");
    }
}
