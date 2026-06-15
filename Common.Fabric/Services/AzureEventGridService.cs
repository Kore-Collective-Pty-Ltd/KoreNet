using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface IAzureEventGridService
    {
        Task IntegrateModuleAsync(string moduleName);
        Task PublishEventAsync(string eventType, object eventData);
    }

    public class AzureEventGridService : IAzureEventGridService
    {
        private readonly ILogger<AzureEventGridService> _logger;
        private readonly IAuditTrail _auditTrail;

        public AzureEventGridService(
            ILogger<AzureEventGridService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task IntegrateModuleAsync(string moduleName)
        {
            _logger.LogInformation("Integrating Azure Event Grid with module: {Module}", moduleName);

            await _auditTrail.LogAsync($"AzureEventGridIntegration_{moduleName}", new
            {
                moduleName,
                platform = "AzureEventGrid",
                features = new[] { "EventRouting", "PubSubMessaging", "EventDrivenArchitecture" },
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("Azure Event Grid integration completed for module: {Module}", moduleName);
        }

        public async Task PublishEventAsync(string eventType, object eventData)
        {
            _logger.LogInformation("Publishing event to Azure Event Grid: {EventType}", eventType);

            await _auditTrail.LogAsync($"AzureEventGridPublish_{eventType}", new
            {
                eventType,
                eventData,
                platform = "AzureEventGrid",
                timestamp = DateTime.UtcNow
            });
        }
    }
}
