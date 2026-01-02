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

    public async Task<string> GenerateKoreIDAsync(KoreIDRequest request)
    {
        try
        {
            var typeCode = request.EntityType switch
            {
                "Escrow" => "01",
                "Transaction" => "02",
                "Message" => "03",
                "Voucher" => "04",
                _ => "07"
            };

            var datePrefix = DateTime.UtcNow.ToString("ddMMyy");
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            var koreId = $"{datePrefix}{typeCode}/{guid}";

            _logger.LogInformation("Generated KoreID: {KoreID} for {EntityType}", koreId, request.EntityType);

            return koreId;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to generate KoreID");
            throw;
        }
    }
}
