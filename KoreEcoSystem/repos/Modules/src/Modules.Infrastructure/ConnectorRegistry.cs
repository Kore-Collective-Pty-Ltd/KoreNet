using System.Collections.Concurrent;
using Microsoft.Extensions.Logging;
using Modules.Core;

namespace Modules.Infrastructure;

/// <summary>
/// Thread-safe in-memory registry for connector plugins.
/// Tracks registered connectors and their health status.
/// </summary>
public sealed class ConnectorRegistry
{
    private readonly ConcurrentDictionary<string, IConnectorPlugin> _connectors = new(StringComparer.OrdinalIgnoreCase);
    private readonly ConcurrentDictionary<string, HealthCheckResult> _healthCache = new(StringComparer.OrdinalIgnoreCase);
    private readonly ILogger<ConnectorRegistry> _logger;

    public ConnectorRegistry(ILogger<ConnectorRegistry> logger) => _logger = logger;

    public void Register(IConnectorPlugin connector)
    {
        ArgumentNullException.ThrowIfNull(connector);
        if (string.IsNullOrWhiteSpace(connector.ConnectorName))
            throw new ArgumentException("Connector name is required.");

        if (_connectors.TryAdd(connector.ConnectorName, connector))
        {
            _logger.LogInformation("Registered connector: {Name} ({Transport})", connector.ConnectorName, connector.TransportType);
        }
        else
        {
            _logger.LogWarning("Connector already registered: {Name}", connector.ConnectorName);
        }
    }

    public IConnectorPlugin? GetConnector(string name)
    {
        _connectors.TryGetValue(name, out var connector);
        return connector;
    }

    public IReadOnlyList<string> GetRegisteredConnectors()
        => _connectors.Keys.ToList().AsReadOnly();

    public async Task<IReadOnlyDictionary<string, HealthCheckResult>> CheckAllHealthAsync(CancellationToken ct = default)
    {
        var results = new ConcurrentDictionary<string, HealthCheckResult>(StringComparer.OrdinalIgnoreCase);

        await Parallel.ForEachAsync(_connectors, ct, async (kvp, token) =>
        {
            try
            {
                var result = await kvp.Value.HealthCheckAsync(token);
                results[kvp.Key] = result;
                _healthCache[kvp.Key] = result;
            }
            catch (Exception ex)
            {
                var failResult = new HealthCheckResult(false, ex.Message);
                results[kvp.Key] = failResult;
                _healthCache[kvp.Key] = failResult;
                _logger.LogError(ex, "Health check failed for connector: {Name}", kvp.Key);
            }
        });

        return results;
    }

    public HealthCheckResult? GetLastHealthStatus(string connectorName)
    {
        _healthCache.TryGetValue(connectorName, out var result);
        return result;
    }

    public int Count => _connectors.Count;
}
