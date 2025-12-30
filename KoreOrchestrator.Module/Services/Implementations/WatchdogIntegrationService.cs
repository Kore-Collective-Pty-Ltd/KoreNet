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

    public async Task<WatchdogResponse> MonitorSystemAsync(WatchdogRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Watchdog: Monitoring system for Type={MonitorType}", request.MonitorType);

        await PublishEventAsync("WATCHDOG_MONITORING_STARTED", request, ct);

        var response = new WatchdogResponse
        {
            MonitorId = $"WATCHDOG-{Guid.NewGuid():N}",
            Status = "MONITORING",
            SystemHealth = "HEALTHY",
            Alerts = new List<string>()
        };

        await PublishEventAsync("WATCHDOG_MONITORING_ACTIVE", response, ct);

        return response;
    }

    public async Task<WatchdogResponse> GetAlertsAsync(WatchdogRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Watchdog: Getting alerts for correlation {CorrelationId}", request.CorrelationId);

        var response = new WatchdogResponse
        {
            MonitorId = request.CorrelationId,
            Status = "RETRIEVED",
            SystemHealth = "HEALTHY",
            Alerts = new List<string>()
        };

        return response;
    }
}
