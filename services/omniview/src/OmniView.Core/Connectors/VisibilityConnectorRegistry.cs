using Microsoft.Extensions.Logging;
using OmniView.Core.Models;

namespace OmniView.Core.Connectors;

/// <summary>
/// Default implementation of the visibility connector registry.
/// Resolves connectors in registration order, with NoOp as fallback.
/// </summary>
public sealed class VisibilityConnectorRegistry : IVisibilityConnectorRegistry
{
    private readonly IEnumerable<IVisibilityConnector> _connectors;
    private readonly ILogger<VisibilityConnectorRegistry> _logger;

    public VisibilityConnectorRegistry(
        IEnumerable<IVisibilityConnector> connectors,
        ILogger<VisibilityConnectorRegistry> logger)
    {
        _connectors = connectors;
        _logger = logger;
    }

    public IEnumerable<IVisibilityConnector> GetAll() => _connectors;

    public IVisibilityConnector? Resolve(VisibilityRecord record)
    {
        // Try to find a non-NoOp connector first
        foreach (var connector in _connectors.Where(c => c.Name != "noop"))
        {
            if (connector.CanHandle(record))
            {
                _logger.LogDebug(
                    "Resolved connector {ConnectorName} for record {RecordId} (bank: {BankName})",
                    connector.Name, record.Id, record.BankName);
                return connector;
            }
        }

        // Fall back to NoOp connector if available
        var noOp = _connectors.FirstOrDefault(c => c.Name == "noop");
        if (noOp is not null)
        {
            _logger.LogDebug(
                "Falling back to NoOp connector for record {RecordId} (bank: {BankName})",
                record.Id, record.BankName);
            return noOp;
        }

        _logger.LogWarning(
            "No connector found for record {RecordId} (bank: {BankName})",
            record.Id, record.BankName);
        return null;
    }
}
