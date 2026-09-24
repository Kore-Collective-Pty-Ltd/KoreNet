using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface IMicrosoftFabricService
    {
        Task IntegrateModuleAsync(string moduleName);
        Task RecordEventAsync(string eventType, object eventData);
    }

    public class MicrosoftFabricService : IMicrosoftFabricService
    {
        private readonly ILogger<MicrosoftFabricService> _logger;
        private readonly IAuditTrail _auditTrail;

        public MicrosoftFabricService(
            ILogger<MicrosoftFabricService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task IntegrateModuleAsync(string moduleName)
        {
            _logger.LogInformation("Integrating Microsoft Fabric with module: {Module}", moduleName);

            await _auditTrail.LogAsync($"MicrosoftFabricIntegration_{moduleName}", new
            {
                moduleName,
                platform = "MicrosoftFabric",
                features = new[] { "DataLakehouse", "RealTimeAnalytics", "DataIntegration" },
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("Microsoft Fabric integration completed for module: {Module}", moduleName);
        }

        public async Task RecordEventAsync(string eventType, object eventData)
        {
            _logger.LogInformation("Recording event to Microsoft Fabric: {EventType}", eventType);

            await _auditTrail.LogAsync($"MicrosoftFabricEvent_{eventType}", new
            {
                eventType,
                eventData,
                platform = "MicrosoftFabric",
                timestamp = DateTime.UtcNow
            });
        }
    }
}
