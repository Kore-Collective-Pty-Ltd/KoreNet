using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;

namespace CardTokenVault.Module.Services;

/// <summary>
/// PRODUCTION CardTokenVault Service
/// All methods require real HSM/token vault integration - no hardcoded data allowed
/// </summary>
public class CardTokenVaultService : ICardTokenVaultService
{
    private readonly ILogger<CardTokenVaultService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;

    // PRODUCTION: No in-memory storage - all tokens must be stored in real HSM/vault

    public CardTokenVaultService(
        ILogger<CardTokenVaultService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
    }

    public Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        _logger.LogError("PRODUCTION: ProcessAsync requires real HSM/token vault integration");
        throw new InvalidOperationException("Card token vault operations require real HSM/token vault integration. No hardcoded results allowed in production.");
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }
}
