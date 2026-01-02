using Fabric.Data.Protos.Omniversal;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// PRODUCTION Router Integration Service
/// All methods require real KoreRouter gRPC service integration - no local routing logic allowed
/// </summary>
public class RouterIntegrationService : IRouterIntegrationService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<RouterIntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    public RouterIntegrationService(
        IConfiguration configuration, 
        ILogger<RouterIntegrationService> logger,
        IHttpClientFactory httpClientFactory)
    {
        _configuration = configuration;
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public Task<RouterDecisionResponse> GetOptimalRouteAsync(RouterDecisionRequest request, CancellationToken ct = default)
    {
        _logger.LogError("PRODUCTION: GetOptimalRouteAsync requires real KoreRouter gRPC service integration");
        throw new InvalidOperationException($"Router decision requires real KoreRouter gRPC service integration. No local hardcoded routing logic allowed in production. CorrelationId: {request.CorrelationId}");
    }
}
