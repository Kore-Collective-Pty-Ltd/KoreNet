using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace Escrow.Module.Services;

public class KoreIDIntegrationService : IKoreIDIntegration
{
    private readonly ILogger<KoreIDIntegrationService> _logger;
    private readonly HttpClient _httpClient;

    public KoreIDIntegrationService(ILogger<KoreIDIntegrationService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("KoreID");
    }

    public Task<string> GenerateKoreIDAsync(KoreIDRequest request)
    {
        // PRODUCTION: ID generation requires real KoreID service integration
        _logger.LogError("PRODUCTION: GenerateKoreIDAsync requires real KoreID service for ID generation");
        throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    }
}
