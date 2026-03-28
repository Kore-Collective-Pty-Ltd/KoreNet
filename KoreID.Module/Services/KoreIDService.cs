using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace KoreID.Module.Services;

public class KoreIDService : IKoreIDService
{
    private readonly ILogger<KoreIDService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    public KoreIDService(
        ILogger<KoreIDService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogInformationAsync("KoreID.ProcessAsync", new { request.Operation });
        
        try
        {
            // Process operation
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "infrastructure",
                ["timestamp"] = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("KoreID.Operation", new { request.Operation, Success = true });
            
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("KoreID.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "77777.7.7", DateTime.UtcNow));
    }

    public async Task<bool> ValidateKoreIDAsync(string koreId, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(koreId))
            return false;

        if (koreId.Length != 34)
            return false;

        await _structuredLogger.LogInformationAsync("KoreID.ValidateKoreIDAsync", new { koreId });
        return true;
    }
}
