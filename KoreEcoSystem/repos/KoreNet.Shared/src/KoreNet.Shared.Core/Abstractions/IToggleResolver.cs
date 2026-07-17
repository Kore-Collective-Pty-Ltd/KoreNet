namespace KoreNet.Shared.Core.Abstractions;

public interface IToggleResolver
{
    Task<ToggleValue> ResolveAsync(string toggleName, ToggleScope scope, CancellationToken cancellationToken = default);
}

public sealed record ToggleScope
{
    public string? InstitutionId { get; init; }
    public string? CorridorId { get; init; }
    public string? RailId { get; init; }
    public string? KoreId { get; init; }
    public string? CurrencyCode { get; init; }
}

public sealed record ToggleValue
{
    public required string ToggleName { get; init; }
    public required bool Enabled { get; init; }
    public string? StringValue { get; init; }
    public decimal? NumericValue { get; init; }
    public required string ResolvedScope { get; init; }
}
