using Common.Fabric.Audit;
using CoreBanking.Connectors.Module.Abstractions;
using Microsoft.Extensions.Logging;

namespace CoreBanking.Connectors.Module.Services;

/// <summary>
/// Registry for all core banking connectors.
/// Manages connector lifecycle, health monitoring, and routing.
/// Registered with KoreOrchestrator for global access.
/// </summary>
public interface IConnectorRegistryService
{
    /// <summary>Get a connector by its ID</summary>
    ICoreBankingConnector? GetConnector(string connectorId);

    /// <summary>Get all registered connectors</summary>
    IReadOnlyList<ICoreBankingConnector> GetAllConnectors();

    /// <summary>Check health of all connectors</summary>
    Task<Dictionary<string, ConnectorHealthResult>> CheckAllHealthAsync(CancellationToken ct = default);

    /// <summary>Discover accounts across all connectors for an institution</summary>
    Task<Dictionary<string, AccountDiscoveryResult>> DiscoverAccountsAcrossAllAsync(
        AccountDiscoveryRequest request, CancellationToken ct = default);

    /// <summary>Query posting status across all connectors</summary>
    Task<PostingStatusResult?> QueryPostingStatusAcrossAllAsync(
        PostingStatusRequest request, CancellationToken ct = default);
}

public class ConnectorRegistryService : IConnectorRegistryService
{
    private readonly IReadOnlyList<ICoreBankingConnector> _connectors;
    private readonly ILogger<ConnectorRegistryService> _logger;
    private readonly IAuditTrail _auditTrail;

    public ConnectorRegistryService(
        IEnumerable<ICoreBankingConnector> connectors,
        ILogger<ConnectorRegistryService> logger,
        IAuditTrail auditTrail)
    {
        _connectors = connectors.ToList().AsReadOnly();
        _logger = logger;
        _auditTrail = auditTrail;
        _logger.LogInformation("ConnectorRegistry initialized with {Count} connectors: {Ids}",
            _connectors.Count, string.Join(", ", _connectors.Select(c => c.ConnectorId)));
    }

    public ICoreBankingConnector? GetConnector(string connectorId)
    {
        return _connectors.FirstOrDefault(c =>
            c.ConnectorId.Equals(connectorId, StringComparison.OrdinalIgnoreCase));
    }

    public IReadOnlyList<ICoreBankingConnector> GetAllConnectors() => _connectors;

    public async Task<Dictionary<string, ConnectorHealthResult>> CheckAllHealthAsync(CancellationToken ct = default)
    {
        _logger.LogInformation("Checking health of all {Count} connectors", _connectors.Count);
        var results = new Dictionary<string, ConnectorHealthResult>();
        var tasks = _connectors.Select(async connector =>
        {
            var result = await connector.CheckHealthAsync(ct);
            return (connector.ConnectorId, result);
        });

        foreach (var (id, result) in await Task.WhenAll(tasks))
        {
            results[id] = result;
        }

        var healthyCount = results.Count(r => r.Value.IsHealthy);
        _logger.LogInformation("Connector health check complete: {Healthy}/{Total} healthy",
            healthyCount, results.Count);

        await _auditTrail.LogAsync("ConnectorRegistryHealthCheck", new
        {
            TotalConnectors = results.Count,
            HealthyConnectors = healthyCount,
            UnhealthyConnectors = results.Count - healthyCount,
            Timestamp = DateTime.UtcNow
        });

        return results;
    }

    public async Task<Dictionary<string, AccountDiscoveryResult>> DiscoverAccountsAcrossAllAsync(
        AccountDiscoveryRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Discovering accounts across all connectors for institution {InstitutionId}",
            request.InstitutionId);

        var results = new Dictionary<string, AccountDiscoveryResult>();
        var tasks = _connectors.Select(async connector =>
        {
            try
            {
                var result = await connector.DiscoverAccountsAsync(request, ct);
                return (connector.ConnectorId, result);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Account discovery failed for connector {ConnectorId}", connector.ConnectorId);
                return (connector.ConnectorId, new AccountDiscoveryResult(false, new List<DiscoveredAccount>(), 0,
                    ErrorMessage: ex.Message));
            }
        });

        foreach (var (id, result) in await Task.WhenAll(tasks))
        {
            results[id] = result;
        }

        return results;
    }

    public async Task<PostingStatusResult?> QueryPostingStatusAcrossAllAsync(
        PostingStatusRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("Querying posting status across all connectors for transaction {TransactionId}",
            request.TransactionId);

        var tasks = _connectors.Select(async connector =>
        {
            try
            {
                var result = await connector.QueryPostingStatusAsync(request, ct);
                return result.Success ? result : null;
            }
            catch
            {
                return null;
            }
        });

        var results = await Task.WhenAll(tasks);
        return results.FirstOrDefault(r => r != null);
    }
}
