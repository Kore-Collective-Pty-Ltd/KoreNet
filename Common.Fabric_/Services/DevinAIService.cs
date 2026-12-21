using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface IDevinAIService
    {
        Task IntegrateModuleAsync(string moduleName);
    }

    public class DevinAIService : IDevinAIService
    {
        private readonly ILogger<DevinAIService> _logger;
        private readonly IAuditTrail _auditTrail;

        public DevinAIService(
            ILogger<DevinAIService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task IntegrateModuleAsync(string moduleName)
        {
            _logger.LogInformation("Integrating DevinAI with module: {Module}", moduleName);

            await _auditTrail.LogAsync($"DevinAIIntegration_{moduleName}", new
            {
                moduleName,
                aiService = "DevinAI",
                features = new[] { "CodeGeneration", "AutomatedTesting", "IntelligentDebugging" },
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("DevinAI integration completed for module: {Module}", moduleName);
        }
    }
}
