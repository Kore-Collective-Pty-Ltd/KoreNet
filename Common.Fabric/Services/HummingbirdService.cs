using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface IHummingbirdService
    {
        Task IntegrateModuleAsync(string moduleName);
    }

    public class HummingbirdService : IHummingbirdService
    {
        private readonly ILogger<HummingbirdService> _logger;
        private readonly IAuditTrail _auditTrail;

        public HummingbirdService(
            ILogger<HummingbirdService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task IntegrateModuleAsync(string moduleName)
        {
            _logger.LogInformation("Integrating Hummingbird with module: {Module}", moduleName);

            await _auditTrail.LogAsync($"HummingbirdIntegration_{moduleName}", new
            {
                moduleName,
                persona = "Hummingbird",
                features = new[] { "RealTimeMonitoring", "FastResponseTime", "LightweightAnalysis" },
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("Hummingbird integration completed for module: {Module}", moduleName);
        }
    }
}
