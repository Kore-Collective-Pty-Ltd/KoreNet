using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public interface ICrossLevelIntegrationService
{
    Task<List<CrossLevelIntegration>> ExecuteCrossLevelIntegrationsAsync(AccessLevel currentLevel, Dictionary<string, object> parameters, CancellationToken cancellationToken = default);
}

/// <summary>
/// PRODUCTION Cross-Level Integration Service
/// All methods require real cross-level integration service calls - no hardcoded capability lists allowed
/// </summary>
public class CrossLevelIntegrationService : ICrossLevelIntegrationService
{
    private readonly ILogger<CrossLevelIntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    public CrossLevelIntegrationService(ILogger<CrossLevelIntegrationService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public Task<List<CrossLevelIntegration>> ExecuteCrossLevelIntegrationsAsync(
        AccessLevel currentLevel, 
        Dictionary<string, object> parameters, 
        CancellationToken cancellationToken = default)
    {
        _logger.LogError("PRODUCTION: ExecuteCrossLevelIntegrationsAsync requires real cross-level integration service");
        throw new InvalidOperationException($"Cross-level integration execution requires real cross-level integration service. No hardcoded capability lists allowed in production. CurrentLevel: {currentLevel}");
    }
}
