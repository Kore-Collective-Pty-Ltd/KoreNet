using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface ISniffSniffService
    {
        Task IntegrateModuleAsync(string moduleName);
    }

    public class SniffSniffService : ISniffSniffService
    {
        private readonly ILogger<SniffSniffService> _logger;
        private readonly IAuditTrail _auditTrail;

        public SniffSniffService(
            ILogger<SniffSniffService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task IntegrateModuleAsync(string moduleName)
        {
            _logger.LogInformation("Integrating SniffSniff with module: {Module}", moduleName);

            await _auditTrail.LogAsync($"SniffSniffIntegration_{moduleName}", new
            {
                moduleName,
                persona = "SniffSniff",
                features = new[] { "NetworkMonitoring", "PacketAnalysis", "AnomalyDetection" },
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("SniffSniff integration completed for module: {Module}", moduleName);
        }
    }
}
