using System.ComponentModel.DataAnnotations;

namespace ACB.Module.Models;

/// <summary>Regional clearing instruction submitted to ACB.</summary>
public sealed record ClearingInstruction
{
    [Required] public string InstructionId { get; init; } = string.Empty;
    [Required] public string OriginBic { get; init; } = string.Empty;
    [Required] public string DestinationBic { get; init; } = string.Empty;
    [Required] public string Corridor { get; init; } = string.Empty;
    [Required, Range(0.01, double.MaxValue)] public decimal Amount { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    public string? Uetr { get; init; }
    public string? RegulatoryRef { get; init; }
    public DateTimeOffset ValueDate { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>ACB clearing result with audit proof.</summary>
public sealed record ClearingResult
{
    public string InstructionId { get; init; } = string.Empty;
    public string ClearingRef { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty;
    public string? SettlementProofHash { get; init; }
    public DateTimeOffset ProcessedAt { get; init; } = DateTimeOffset.UtcNow;
    public string CorrelationId { get; init; } = string.Empty;
}

/// <summary>Interbank settlement instruction.</summary>
public sealed record InterbankSettlementRequest
{
    [Required] public string SettlementId { get; init; } = string.Empty;
    [Required] public string DebtorBic { get; init; } = string.Empty;
    [Required] public string CreditorBic { get; init; } = string.Empty;
    [Required, Range(0.01, double.MaxValue)] public decimal Amount { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    public string? Uetr { get; init; }
    public string SettlementWindow { get; init; } = string.Empty;
}

/// <summary>Corridor liquidity position.</summary>
public sealed record CorridorLiquidityPosition
{
    public string CorridorId { get; init; } = string.Empty;
    public string OriginCountry { get; init; } = string.Empty;
    public string DestinationCountry { get; init; } = string.Empty;
    public decimal AvailableLiquidity { get; init; }
    public string Currency { get; init; } = string.Empty;
    public string LiquidityStatus { get; init; } = string.Empty;
    public DateTimeOffset AsAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Sovereign settlement coordination request.</summary>
public sealed record SovereignCoordinationRequest
{
    [Required] public string NationCode { get; init; } = string.Empty;
    [Required] public string CentralBankBic { get; init; } = string.Empty;
    [Required] public string SettlementType { get; init; } = string.Empty;
    [Required, Range(0.01, double.MaxValue)] public decimal Amount { get; init; }
    [Required] public string Currency { get; init; } = string.Empty;
    public string? TreatyReference { get; init; }
}
