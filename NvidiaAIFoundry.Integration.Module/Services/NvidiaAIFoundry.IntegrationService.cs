using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace NvidiaAIFoundry.Integration.Module.Services;

public class NvidiaAIFoundryIntegrationService : INvidiaAIFoundryIntegrationService
{
    private readonly ILogger<NvidiaAIFoundryIntegrationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    public NvidiaAIFoundryIntegrationService(
        ILogger<NvidiaAIFoundryIntegrationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("NvidiaAIFoundry.Integration.ProcessAsync", new { request.Operation }, LogLevel.Information);
        
        try
        {
            // Process operation
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "ai-integration",
                ["timestamp"] = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("NvidiaAIFoundry.Integration.Operation", new { request.Operation, Success = true });
            
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("NvidiaAIFoundry.Integration.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow, 0, 0));
    }
}
