using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models;
using KoreRouter.Module.Protos;

namespace KoreNet.API.Services;

/// <summary>
/// Routes payment decisions through the KoreRouter gRPC service.
/// Fails closed: any transport or RPC failure propagates as an exception so callers
/// cannot mistake a fabricated local route for a router decision.
/// </summary>
public class KoreRouterIntegrationService : IKoreRouterIntegrationService
{
    private readonly ILogger<KoreRouterIntegrationService> _logger;
    private readonly string _koreRouterEndpoint;

    public KoreRouterIntegrationService(
        ILogger<KoreRouterIntegrationService> logger,
        IConfiguration configuration)
    {
        _logger = logger;
        _koreRouterEndpoint = configuration["KoreRouter:GrpcEndpoint"] ?? "http://korerouter.default.svc.cluster.local:50051";
    }

    public async Task<RouterDecisionResponse> GetOptimalRouteAsync(RouterDecisionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("KoreRouter: Requesting optimal route for {Amount} {Currency} from {Source} to {Target}",
            request.Amount, request.SourceCurrency, request.SourceCountry, request.TargetCountry);

        using var channel = GrpcChannel.ForAddress(_koreRouterEndpoint);
        var client = new global::KoreRouter.Module.Protos.KoreRouterService.KoreRouterServiceClient(channel);
        var routeRequest = new RouteRequest
        {
            KoreId = request.KoreId,
            Amount = (double)request.Amount,
            SourceCurrency = request.SourceCurrency,
            TargetCurrency = request.TargetCurrency,
            Priority = request.Priority ?? "STANDARD"
        };

        var route = await client.FindOptimalRouteAsync(routeRequest, cancellationToken: ct);

        return new RouterDecisionResponse
        {
            SelectedRail = route.SelectedRail,
            EstimatedDurationSeconds = (int)Math.Round(route.EstimatedTimeSeconds),
            EstimatedCost = (decimal)route.TotalCost,
            RouteHops = route.Steps.Select(step => $"{step.RailType}:{step.Provider}").ToList()
        };
    }

    public async Task<bool> HealthCheckAsync(CancellationToken ct = default)
    {
        try
        {
            using var channel = GrpcChannel.ForAddress(_koreRouterEndpoint);
            var client = new global::KoreRouter.Module.Protos.KoreRouterService.KoreRouterServiceClient(channel);
            var health = await client.GetHealthAsync(new HealthRequest(), cancellationToken: ct);
            return health.IsHealthy;
        }
        catch
        {
            return false;
        }
    }
}
