using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace PaymentReconciliation.Module.Services;

public class PaymentReconciliationService : IPaymentReconciliationService
{
    private readonly ILogger<PaymentReconciliationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    public PaymentReconciliationService(
        ILogger<PaymentReconciliationService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("PaymentReconciliation.ProcessAsync", new { request.Operation }, LogLevel.Information);
        
        try
        {
            // Process operation
            var result = new Dictionary<string, object>
            {
                ["orchestrationLevel"] = "Military",
                ["category"] = "financial",
                ["timestamp"] = DateTime.UtcNow
            };

            await _auditTrail.LogAsync("PaymentReconciliation.Operation", new { request.Operation, Success = true });
            
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("PaymentReconciliation.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7777.7.7", DateTime.UtcNow));
    }
}
