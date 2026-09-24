using System.ComponentModel.DataAnnotations;

namespace GRU.Module.Models;

/// <summary>Current state of the Global Reserve Unit.</summary>
public sealed record GruState
{
    public string GruId { get; init; } = "GRU-SOVEREIGN-UNIT-001";
    public decimal TotalReserveUsd { get; init; }
    public decimal GruUnitValue { get; init; }
    public string GruStatus { get; init; } = "ACTIVE";
    public int OracleInputCount { get; init; }
    public DateTimeOffset LastComputedAt { get; init; } = DateTimeOffset.UtcNow;
    public string CorrelationId { get; init; } = string.Empty;
}

/// <summary>Oracle price/value input for GRU computation.</summary>
public sealed record OracleInput
{
    [Required] public string OracleId { get; init; } = string.Empty;
    [Required] public string AssetCode { get; init; } = string.Empty;
    [Required] public string AssetClass { get; init; } = string.Empty; // COMMODITY, FIAT, CRYPTO, REAL_ESTATE
    [Required, Range(0.01, double.MaxValue)] public decimal ValueUsd { get; init; }
    [Required] public string OracleSource { get; init; } = string.Empty;
    public string? SignatureProof { get; init; }
    public DateTimeOffset ReceivedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Reserve basket composition — the assets backing the GRU.</summary>
public sealed record ReserveBasket
{
    public string BasketId { get; init; } = string.Empty;
    public IReadOnlyList<BasketComponent> Components { get; init; } = Array.Empty<BasketComponent>();
    public decimal TotalValueUsd { get; init; }
    public decimal GruUnitValue { get; init; }
    public DateTimeOffset ComputedAt { get; init; } = DateTimeOffset.UtcNow;
}

public sealed record BasketComponent
{
    public string AssetCode { get; init; } = string.Empty;
    public string AssetClass { get; init; } = string.Empty;
    public decimal WeightPercent { get; init; }
    public decimal ValueUsd { get; init; }
    public string OracleSource { get; init; } = string.Empty;
}

/// <summary>GRU valuation computation result.</summary>
public sealed record GruValuationResult
{
    public decimal ComputedGruUnitValue { get; init; }
    public decimal TotalReserveBackingUsd { get; init; }
    public int InputsUsed { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset ComputedAt { get; init; } = DateTimeOffset.UtcNow;
}
