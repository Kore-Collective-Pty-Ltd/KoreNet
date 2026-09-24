using Microsoft.Extensions.Logging;
using OmniView.Core.Models;

namespace OmniView.Core.Connectors;

/// <summary>
/// Fallback connector that handles records when no other connector matches.
/// Always returns a "not handled" failure result.
/// </summary>
public sealed class NoOpVisibilityConnector : IVisibilityConnector
{
    private readonly ILogger<NoOpVisibilityConnector> _logger;

    public string Name => "noop";

    public NoOpVisibilityConnector(ILogger<NoOpVisibilityConnector> logger)
    {
        _logger = logger;
    }

    public bool CanHandle(VisibilityRecord record)
    {
        // NoOp connector can handle any record as a fallback
        return true;
    }

    public Task<ConnectorResult> ExecuteAsync(VisibilityRecord record, CancellationToken ct = default)
    {
        _logger.LogWarning(
            "NoOp connector invoked for record {RecordId} - no configured connector for bank {BankName}",
            record.Id, record.BankName);

        return Task.FromResult(ConnectorResult.Fail(
            $"No connector configured for bank: {record.BankName ?? "unknown"}. " +
            "Add a mapping in VisibilityConnectors:Mappings configuration."));
    }
}
