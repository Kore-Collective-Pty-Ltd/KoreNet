namespace OmegaOmega.KoreNet.Core.Domain;

public sealed class RailSummary
{
    public Guid Id { get; init; } = Guid.NewGuid();
    public string Name { get; init; } = string.Empty;
    public string Type { get; init; } = string.Empty;
    public string Institution { get; init; } = string.Empty;
    public bool Active { get; init; }
}
