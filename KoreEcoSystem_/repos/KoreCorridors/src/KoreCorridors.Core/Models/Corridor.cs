namespace KoreCorridors.Core.Models;

public sealed record Corridor
{
    public required string CorridorId { get; init; }
    public required string SourceInstitutionId { get; init; }
    public required string DestinationInstitutionId { get; init; }
    public required string SourceCountry { get; init; }
    public required string DestinationCountry { get; init; }
    public required string SourceCurrency { get; init; }
    public required string DestinationCurrency { get; init; }
    public required string RailType { get; init; }
    public required string Status { get; init; }
    public bool IsAuthorized { get; init; }
    public bool IsEnabled { get; init; }
    public bool IsFrozen { get; init; }
    public decimal DriftScore { get; init; }
    public int ConsecutiveFailures { get; init; }
    public DateTimeOffset CreatedAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? LastTransactionAt { get; init; }
    public string? FreezeReason { get; init; }
}
