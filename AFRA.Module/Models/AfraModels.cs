using System.ComponentModel.DataAnnotations;

namespace AFRA.Module.Models;

/// <summary>African sovereign resource asset registration.</summary>
public sealed record ResourceAsset
{
    [Required] public string AssetId { get; init; } = string.Empty;
    [Required] public string NationCode { get; init; } = string.Empty;
    [Required] public string ResourceType { get; init; } = string.Empty; // OIL, GAS, GOLD, DIAMOND, COBALT, LITHIUM, LAND
    [Required] public string ResourceName { get; init; } = string.Empty;
    [Required, Range(0.01, double.MaxValue)] public decimal QuantityUnits { get; init; }
    [Required] public string UnitOfMeasure { get; init; } = string.Empty;
    public string? GeoCoordinates { get; init; }
    public string? CertificationRef { get; init; }
    public decimal? EstimatedValueUsd { get; init; }
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;
    public string Status { get; init; } = "REGISTERED";
}

/// <summary>Commodity market valuation from AFRA oracle.</summary>
public sealed record CommodityValuation
{
    public string CommodityCode { get; init; } = string.Empty;
    public string CommodityName { get; init; } = string.Empty;
    public decimal SpotPriceUsd { get; init; }
    public decimal SpotPriceXaf { get; init; }
    public decimal GruWeightedValue { get; init; }
    public string OracleSource { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset ValuatedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>GRU reserve backing contribution from AFRA assets.</summary>
public sealed record ReserveBackingContribution
{
    [Required] public string ContributionId { get; init; } = string.Empty;
    [Required] public string AssetId { get; init; } = string.Empty;
    [Required, Range(0.01, double.MaxValue)] public decimal ContributionAmountUsd { get; init; }
    [Required] public string GruTargetBasket { get; init; } = string.Empty;
    public string Status { get; init; } = "PENDING";
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset SubmittedAt { get; init; } = DateTimeOffset.UtcNow;
}
