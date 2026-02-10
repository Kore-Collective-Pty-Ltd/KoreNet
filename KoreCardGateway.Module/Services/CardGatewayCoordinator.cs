using KoreCardGateway.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreCardGateway.Module.Services;

public interface ICardGatewayCoordinator
{
    Task<CardNetworkResponse> RouteTransactionAsync(string network, CardNetworkRequest request, CancellationToken cancellationToken = default);
    Task<CardValidationResponse> ValidateCardAsync(string network, CardValidationRequest request, CancellationToken cancellationToken = default);
    Task<Dictionary<string, bool>> CheckAllNetworksHealthAsync(CancellationToken cancellationToken = default);
    IEnumerable<string> GetAvailableNetworks();
}

public class CardGatewayCoordinator : ICardGatewayCoordinator
{
    private readonly IEnumerable<ICardNetworkService> _networkServices;
    private readonly ILogger<CardGatewayCoordinator> _logger;
    private readonly Dictionary<string, ICardNetworkService> _networkMap;

    public CardGatewayCoordinator(
        IEnumerable<ICardNetworkService> networkServices,
        ILogger<CardGatewayCoordinator> logger)
    {
        _networkServices = networkServices;
        _logger = logger;
        _networkMap = networkServices.ToDictionary(s => s.NetworkName, StringComparer.OrdinalIgnoreCase);
    }

    public async Task<CardNetworkResponse> RouteTransactionAsync(
        string network, 
        CardNetworkRequest request, 
        CancellationToken cancellationToken = default)
    {
        if (!_networkMap.TryGetValue(network, out var networkService))
        {
            _logger.LogError("Network {Network} not found or not configured", network);
            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = $"Network {network} not available"
            };
        }

        try
        {
            _logger.LogInformation("Routing transaction {TransactionId} to {Network}", 
                request.TransactionId, network);

            return await networkService.ProcessTransactionAsync(request, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error routing transaction {TransactionId} to {Network}", 
                request.TransactionId, network);

            return new CardNetworkResponse
            {
                Success = false,
                TransactionId = request.TransactionId,
                Status = "ERROR",
                Message = ex.Message
            };
        }
    }

    public async Task<CardValidationResponse> ValidateCardAsync(
        string network, 
        CardValidationRequest request, 
        CancellationToken cancellationToken = default)
    {
        if (!_networkMap.TryGetValue(network, out var networkService))
        {
            _logger.LogError("Network {Network} not found or not configured", network);
            return new CardValidationResponse
            {
                IsValid = false,
                ValidationErrors = new List<string> { $"Network {network} not available" }
            };
        }

        return await networkService.ValidateCardAsync(request, cancellationToken);
    }

    public async Task<Dictionary<string, bool>> CheckAllNetworksHealthAsync(CancellationToken cancellationToken = default)
    {
        var healthChecks = new Dictionary<string, bool>();

        var tasks = _networkServices.Select(async service =>
        {
            var isHealthy = await service.CheckHealthAsync(cancellationToken);
            return (service.NetworkName, isHealthy);
        });

        var results = await Task.WhenAll(tasks);

        foreach (var (networkName, isHealthy) in results)
        {
            healthChecks[networkName] = isHealthy;
        }

        return healthChecks;
    }

    public IEnumerable<string> GetAvailableNetworks()
    {
        return _networkMap.Keys;
    }
}
