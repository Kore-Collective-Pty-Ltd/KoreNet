using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace BitcoinService.Module.Services;

public class BitcoinServiceService : IBitcoinServiceService
{
    private readonly ILogger<BitcoinServiceService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;

    public BitcoinServiceService(
        ILogger<BitcoinServiceService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("BitcoinService.ProcessAsync", new { request.Operation }, LogLevel.Information);
        
        try
        {
            // Process operation
            var result = new Dictionary<string, object>
            {
                ["category"] = "blockchain",
                ["timestamp"] = DateTime.UtcNow,
                ["evidenceBasis"] = "request was accepted, logged and audited by this module; no Bitcoin node, ledger or downstream provider was contacted and no blockchain state was read or written"
            };

            await _auditTrail.LogAsync("BitcoinService.Operation", new { request.Operation, Success = true });
            
            return new ServiceResult(true, "Operation completed successfully", result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing operation {Operation}", request.Operation);
            await _auditTrail.LogAsync("BitcoinService.Error", new { request.Operation, Error = ex.Message });
            return new ServiceResult(false, ex.Message, new Dictionary<string, object>());
        }
    }

    // Reports this process's own liveness and its real assembly version. It does NOT
    // probe the Bitcoin node, so IsHealthy must not be read as "Bitcoin RPC is reachable".
    public Task<HealthCheckResult> GetHealthAsync()
    {
        var version = typeof(BitcoinServiceService).Assembly.GetName().Version?.ToString() ?? string.Empty;
        return Task.FromResult(new HealthCheckResult(true, version, DateTime.UtcNow));
    }
}
