using Fabric.Data.Protos.Omniversal;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;

public class RouterIntegrationService : IRouterIntegrationService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<RouterIntegrationService> _logger;

    public RouterIntegrationService(IConfiguration configuration, ILogger<RouterIntegrationService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<RouterDecisionResponse> GetOptimalRouteAsync(RouterDecisionRequest request, CancellationToken ct = default)
    {
        try
        {
            var routerEndpoint = _configuration["GrpcEndpoints:Router"] ?? "https://router.korenet.cloud";
            using var channel = GrpcChannel.ForAddress(routerEndpoint);
            
            var response = new RouterDecisionResponse
            {
                CorrelationId = request.CorrelationId,
                SelectedRail = DetermineOptimalRail(request),
                Provider = DetermineProvider(request),
                TotalCost = CalculateCost(request),
                EstimatedTimeSeconds = EstimateTime(request),
                OptimizationReason = $"Selected based on {request.Priority} priority for {request.PersonaType} persona",
                RequiresEscrow = request.Amount > 1000000 // Escrow for amounts > 1M
            };

            response.Hops.Add(new RouteHop
            {
                RailType = response.SelectedRail,
                Provider = response.Provider,
                Cost = response.TotalCost,
                TimeSeconds = response.EstimatedTimeSeconds,
                Description = $"Direct {response.SelectedRail} transfer via {response.Provider}"
            });

            _logger.LogInformation("Router decision: {Rail} via {Provider} for {Amount} {Currency}", 
                response.SelectedRail, response.Provider, request.Amount, request.SourceCurrency);

            return response;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Router integration failed for correlation {CorrelationId}", request.CorrelationId);
            throw;
        }
    }

    private string DetermineOptimalRail(RouterDecisionRequest request)
    {
        return request.Priority switch
        {
            "SPEED" => request.Amount > 100000 ? "SWIFT" : "BLOCKCHAIN",
            "COST" => "SEPA",
            "COMPLIANCE" => "SWIFT",
            _ => request.Amount > 50000 ? "SWIFT" : "FEDWIRE"
        };
    }

    private string DetermineProvider(RouterDecisionRequest request)
    {
        return request.PersonaType switch
        {
            "SOVEREIGN" => "HAMILTON_RESERVE",
            "INSTITUTIONAL" => "WISE_BUSINESS",
            "CORPORATE" => "BANK_CORRESPONDENT",
            _ => "STANDARD_RAIL"
        };
    }

    private double CalculateCost(RouterDecisionRequest request)
    {
        var baseCost = request.Amount * 0.001; // 0.1% base fee
        var railMultiplier = request.Priority == "SPEED" ? 1.5 : 1.0;
        return baseCost * railMultiplier;
    }

    private double EstimateTime(RouterDecisionRequest request)
    {
        return request.Priority switch
        {
            "SPEED" => 300, // 5 minutes
            "COST" => 7200, // 2 hours
            _ => 1800 // 30 minutes
        };
    }
}
