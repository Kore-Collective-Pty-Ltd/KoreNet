using OmniView.Core.Models;

namespace OmniView.Core.Connectors;

/// <summary>
/// Abstraction for a pluggable visibility connector that can execute repair actions
/// against external bank/core systems.
/// </summary>
public interface IVisibilityConnector
{
    /// <summary>
    /// Unique name identifying this connector (e.g., "http-generic", "noop").
    /// </summary>
    string Name { get; }

    /// <summary>
    /// Determines if this connector can handle the given visibility record.
    /// </summary>
    bool CanHandle(VisibilityRecord record);

    /// <summary>
    /// Executes the repair action for the given visibility record.
    /// </summary>
    Task<ConnectorResult> ExecuteAsync(VisibilityRecord record, CancellationToken ct = default);
}
