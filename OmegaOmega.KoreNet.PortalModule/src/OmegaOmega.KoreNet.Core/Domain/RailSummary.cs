namespace OmegaOmega.KoreNet.Core.Domain;

public sealed class RailSummary
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string Name { get; init; } = string.Empty;
    public string Type { get; init; } = string.Empty;
    public string Institution { get; init; } = string.Empty;
    public bool Active { get; init; }
}
