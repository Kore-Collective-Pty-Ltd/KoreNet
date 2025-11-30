namespace OmegaOmega.KoreNet.Core.Domain;

public sealed class VaultSummary
{
    public Guid Id { get; init; } = Guid.NewGuid();
    public string Name { get; init; } = string.Empty;
    public string Institution { get; init; } = string.Empty;
    public decimal NominalValue { get; init; }
    public string Currency { get; init; } = "USD";
    public int ActiveRails { get; init; }
    public int Jurisdictions { get; init; }
}
