namespace KoreLedger.Core.Models;

public sealed record LedgerEntry
{
    public required string EntryId { get; init; }
    public required string AccountId { get; init; }
    public required string TransactionId { get; init; }
    public required string EntryType { get; init; }
    public decimal Amount { get; init; }
    public required string Currency { get; init; }
    public required string Status { get; init; }
    public DateTimeOffset PostedAt { get; init; } = DateTimeOffset.UtcNow;
    public string? Narrative { get; init; }
    public string? CorrelationId { get; init; }
}

public sealed record CreditLineResult
{
    public required string InstitutionId { get; init; }
    public decimal CreditLimit { get; init; }
    public decimal CurrentUtilization { get; init; }
    public decimal AvailableCredit => CreditLimit - CurrentUtilization;
    public decimal UtilizationPercentage => CreditLimit > 0 ? (CurrentUtilization / CreditLimit) * 100 : 0;
    public required string Status { get; init; }
}

public sealed record ExposureResult
{
    public required string InstitutionId { get; init; }
    public required string CounterpartyId { get; init; }
    public decimal GrossExposure { get; init; }
    public decimal NetExposure { get; init; }
    public decimal CollateralHeld { get; init; }
    public required string RiskRating { get; init; }
}
