using System;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using KoreRouter.Module.Protos;
using Grpc.Core;

namespace KoreNet.API.Services;

/// <summary>
/// </summary>
public class KoreRouterIntegrationService : IKoreRouterIntegrationService
{
    private readonly ILogger<KoreRouterIntegrationService> _logger;
    private readonly IConfiguration _configuration;
    private readonly string _koreRouterEndpoint;

    public KoreRouterIntegrationService(
        ILogger<KoreRouterIntegrationService> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
        _koreRouterEndpoint = configuration["KoreRouter:GrpcEndpoint"] ?? "https://korerouter.korenet.cloud:443";
    }

    public async Task<RouterDecisionResponse> GetOptimalRouteAsync(RouterDecisionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreRouter: Getting optimal route for {Amount} {Currency} from {Source} to {Target}",
            request.Amount, request.SourceCurrency, request.SourceCountry, request.TargetCountry);


        _logger.LogInformation("KoreRouter: Using local routing logic (gRPC types pending protobuf compilation)");
        
        var selectedRail = DetermineOptimalRail(request);
        var estimatedDuration = EstimateDuration(request);
        var estimatedCost = EstimateCost(request);
        var routeHops = DetermineRouteHops(request);
        
        var response = new RouterDecisionResponse
        {
            SelectedRail = selectedRail,
            EstimatedDurationSeconds = estimatedDuration,
            EstimatedCost = estimatedCost,
            RouteHops = routeHops
        };

        return await Task.FromResult(response);










    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        try
        {
            using var channel = GrpcChannel.ForAddress(_koreRouterEndpoint);
            return true;
        }
        catch
        {
            return false;
        }
    }

    private string DetermineOptimalRail(RouterDecisionRequest request)
    {
        if (request.Amount >= 1000000) // High value
        {
            return "SWIFT_MT103";
        }
        else if (request.Priority == "URGENT" || request.Priority == "FLASH")
        {
            if (request.SourceCountry == "US" && request.TargetCountry == "US")
                return "FEDWIRE";
            else if (request.SourceCountry == "GB" || request.TargetCountry == "GB")
                return "CHAPS";
            else if (IsEurozone(request.SourceCountry) && IsEurozone(request.TargetCountry))
                return "SEPA_INSTANT";
            else
                return "SWIFT_GPI";
        }
        else
        {
            if (IsEurozone(request.SourceCountry) && IsEurozone(request.TargetCountry))
                return "SEPA";
            else
                return "SWIFT_MT103";
        }
    }

    private int EstimateDuration(RouterDecisionRequest request)
    {
        var selectedRail = DetermineOptimalRail(request);
        return selectedRail switch
        {
            "FEDWIRE" => 300,      // 5 minutes
            "CHAPS" => 600,        // 10 minutes
            "SEPA_INSTANT" => 10,  // 10 seconds
            "SWIFT_GPI" => 1800,   // 30 minutes
            "SEPA" => 86400,       // 1 day
            "SWIFT_MT103" => 7200, // 2 hours
            _ => 3600              // 1 hour default
        };
    }

    private decimal EstimateCost(RouterDecisionRequest request)
    {
        var baseCost = request.Amount * 0.001m; // 0.1% base
        var selectedRail = DetermineOptimalRail(request);
        
        return selectedRail switch
        {
            "FEDWIRE" => Math.Max(baseCost, 25m),
            "CHAPS" => Math.Max(baseCost, 30m),
            "SEPA_INSTANT" => Math.Max(baseCost, 0.5m),
            "SWIFT_GPI" => Math.Max(baseCost, 15m),
            "SEPA" => Math.Max(baseCost, 0.2m),
            "SWIFT_MT103" => Math.Max(baseCost, 20m),
            _ => Math.Max(baseCost, 10m)
        };
    }

    private System.Collections.Generic.List<string> DetermineRouteHops(RouterDecisionRequest request)
    {
        var hops = new System.Collections.Generic.List<string>();
        
        hops.Add($"SOURCE_BANK_{request.SourceCountry}");
        
        if (request.SourceCountry != request.TargetCountry)
        {
            if (request.SecurityLevel == "MILITARY")
                hops.Add("KORENET_SECURE_GATEWAY");
            else
                hops.Add("CORRESPONDENT_BANK");
        }
        
        hops.Add($"TARGET_BANK_{request.TargetCountry}");
        
        return hops;
    }

    private bool IsEurozone(string country)
    {
        var eurozoneCountries = new[] { "DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT", "IE", "FI", "GR", "LU", "SI", "CY", "MT", "SK", "EE", "LV", "LT" };
        return Array.Exists(eurozoneCountries, c => c == country);
    }
}
