namespace KoreToggles.Core.Models;

public sealed record Toggle
{
    public required string Name { get; init; }
    public required string Scope { get; init; }
    public bool Enabled { get; init; }
    public string? StringValue { get; init; }
    public decimal? NumericValue { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ModifiedAt { get; init; }
    public string? ModifiedBy { get; init; }
    public string? LickSignature { get; init; }
    public string? LickKeyId { get; init; }
}

public enum ToggleScopeLevel
{
    Global = 0,
    Institution = 1,
    Corridor = 2,
    Rail = 3,
    KoreId = 4,
    Currency = 5
}
