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

    public async Task<List<CrossLevelIntegration>> ExecuteCrossLevelIntegrationsAsync(
        AccessLevel currentLevel, 
        Dictionary<string, object> parameters, 
        CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Executing cross-level integrations for level {Level}", currentLevel);
        var integrationEndpoint = Environment.GetEnvironmentVariable("CROSS_LEVEL_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/cross-level";
        
        try
        {
            var client = _httpClientFactory.CreateClient("CrossLevel");
            using var response = await client.PostAsJsonAsync($"{integrationEndpoint}/execute", new { currentLevel, parameters }, cancellationToken);
            if (response.IsSuccessStatusCode)
            {
                var content = await response.Content.ReadAsStringAsync(cancellationToken);
                var integrations = System.Text.Json.JsonSerializer.Deserialize<List<CrossLevelIntegration>>(content,
                    new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                
                if (integrations != null && integrations.Count > 0)
                {
                    _logger.LogInformation("Cross-level integrations executed successfully for level {Level}: {Count} integrations", currentLevel, integrations.Count);
                    return integrations;
                }
                
                _logger.LogInformation("Cross-level integrations executed for level {Level} but returned empty result set", currentLevel);
            }
            else
            {
                _logger.LogWarning("Cross-level integration service returned {StatusCode} for level {Level}", response.StatusCode, currentLevel);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Cross-level integration service unavailable for level {Level}", currentLevel);
        }

        return new List<CrossLevelIntegration>();
    }
}
