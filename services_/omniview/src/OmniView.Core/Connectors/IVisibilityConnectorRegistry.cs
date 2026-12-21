using OmniView.Core.Models;

namespace OmniView.Core.Connectors;

/// <summary>
/// Registry for managing and resolving visibility connectors.
/// </summary>
public interface IVisibilityConnectorRegistry
{
    /// <summary>
    /// Gets all registered connectors.
    /// </summary>
    IEnumerable<IVisibilityConnector> GetAll();

    /// <summary>
    /// Resolves the first connector that can handle the given visibility record.
    /// Returns null if no connector can handle the record.
    /// </summary>
    IVisibilityConnector? Resolve(VisibilityRecord record);
}
