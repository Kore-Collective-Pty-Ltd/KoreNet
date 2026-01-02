namespace OmegaOmega.KoreNet.Core.Domain;

public sealed class VaultSummary
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string Name { get; init; } = string.Empty;
    public string Institution { get; init; } = string.Empty;
    public decimal NominalValue { get; init; }
    public string Currency { get; init; } = "USD";
    public int ActiveRails { get; init; }
    public int Jurisdictions { get; init; }
}
