using Fabric.Data.Protos.Omniversal;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// PRODUCTION Settlement Integration Service
/// All methods require real settlement rail integrations - no Guid.NewGuid() ID generation or local message generation allowed
/// </summary>
public class SettlementIntegrationService : ISettlementIntegrationService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<SettlementIntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    public SettlementIntegrationService(
        IConfiguration configuration, 
        ILogger<SettlementIntegrationService> logger,
        IHttpClientFactory httpClientFactory)
    {
        _configuration = configuration;
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public Task<SettlementOrderResponse> ExecuteSettlementAsync(SettlementOrderRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: ExecuteSettlementAsync requires real settlement rail integration");
        throw new InvalidOperationException($"Settlement execution requires real settlement rail integration (SWIFT, Fedwire, SEPA). No Guid.NewGuid() settlement ID generation or local MT103/PACS008 message generation allowed in production. UETR: {request.Uetr}");
    }
}
