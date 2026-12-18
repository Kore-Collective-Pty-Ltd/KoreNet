using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

/// <summary>
/// Capital Impact Engine interface for RWA, liquidity, exposure, and stress scenario calculations.
/// </summary>
public interface ICapitalImpactEngine
{
    /// <summary>
    /// Calculates the capital impact for a ledger entry.
    /// </summary>
    Task<CapitalImpact> CalculateImpactAsync(LedgerEntry entry);
    
    /// <summary>
    /// Calculates Risk-Weighted Assets for an entry.
    /// </summary>
    Task<RwaCalculationResult> CalculateRwaAsync(LedgerEntry entry);
    
    /// <summary>
    /// Calculates liquidity usage for an entry.
    /// </summary>
    Task<LiquidityCalculationResult> CalculateLiquidityUsageAsync(LedgerEntry entry);
    
    /// <summary>
    /// Calculates exposure for an entry.
    /// </summary>
    Task<ExposureCalculationResult> CalculateExposureAsync(LedgerEntry entry);
    
    /// <summary>
    /// Runs stress scenarios for an entry.
    /// </summary>
    Task<List<StressTestResult>> RunStressScenariosAsync(LedgerEntry entry);
    
    /// <summary>
    /// Runs a specific stress scenario.
    /// </summary>
    Task<StressTestResult> RunStressScenarioAsync(LedgerEntry entry, StressScenarioType scenarioType);
    
    /// <summary>
    /// Gets the capital impact classification for an amount and risk weight.
    /// </summary>
    CapitalImpactClass GetImpactClass(decimal riskWeight);
    
    /// <summary>
    /// Validates if an entry passes capital requirements.
    /// </summary>
    Task<CapitalValidationResult> ValidateCapitalRequirementsAsync(LedgerEntry entry);
    
    /// <summary>
    /// Calculates aggregate capital impact for multiple entries.
    /// </summary>
    Task<AggregateCapitalImpact> CalculateAggregateImpactAsync(List<LedgerEntry> entries);
}

/// <summary>
/// Result of RWA calculation.
/// </summary>
public class RwaCalculationResult
{
    public Guid EntryId { get; set; }
    public decimal ExposureAmount { get; set; }
    public decimal RiskWeight { get; set; }
    public decimal RwaAmount { get; set; }
    public string AssetClass { get; set; } = string.Empty;
    public string RiskCategory { get; set; } = string.Empty;
    public string CalculationMethod { get; set; } = "STANDARDIZED";
    public DateTime CalculatedAtUtc { get; set; } = DateTime.UtcNow;
    public Dictionary<string, decimal> ComponentBreakdown { get; set; } = new();
}

/// <summary>
/// Result of liquidity calculation.
/// </summary>
public class LiquidityCalculationResult
{
    public Guid EntryId { get; set; }
    public decimal LiquidityUsage { get; set; }
    public decimal LcrImpact { get; set; }
    public decimal NsfrImpact { get; set; }
    public decimal HighQualityLiquidAssets { get; set; }
    public decimal NetCashOutflows { get; set; }
    public decimal AvailableStableFunding { get; set; }
    public decimal RequiredStableFunding { get; set; }
    public string LiquidityCategory { get; set; } = string.Empty;
    public DateTime CalculatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Result of exposure calculation.
/// </summary>
public class ExposureCalculationResult
{
    public Guid EntryId { get; set; }
    public decimal CurrentExposure { get; set; }
    public decimal PotentialFutureExposure { get; set; }
    public decimal ExposureAtDefault { get; set; }
    public decimal ProbabilityOfDefault { get; set; }
    public decimal LossGivenDefault { get; set; }
    public decimal ExpectedLoss { get; set; }
    public decimal UnexpectedLoss { get; set; }
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyRating { get; set; } = string.Empty;
    public string ExposureType { get; set; } = string.Empty;
    public DateTime CalculatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Result of capital validation.
/// </summary>
public class CapitalValidationResult
{
    public bool PassesRequirements { get; set; }
    public Guid EntryId { get; set; }
    public decimal RequiredCapital { get; set; }
    public decimal AvailableCapital { get; set; }
    public decimal CapitalRatio { get; set; }
    public decimal MinimumCapitalRatio { get; set; }
    public List<string> Violations { get; set; } = new();
    public List<string> Warnings { get; set; } = new();
    public DateTime ValidatedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Aggregate capital impact for multiple entries.
/// </summary>
public class AggregateCapitalImpact
{
    public int EntryCount { get; set; }
    public decimal TotalRwa { get; set; }
    public decimal TotalExposure { get; set; }
    public decimal TotalExpectedLoss { get; set; }
    public decimal TotalUnexpectedLoss { get; set; }
    public decimal TotalLiquidityUsage { get; set; }
    public decimal AverageLcrImpact { get; set; }
    public decimal AverageNsfrImpact { get; set; }
    public Dictionary<CapitalImpactClass, int> ImpactClassDistribution { get; set; } = new();
    public Dictionary<string, decimal> ExposureByCounterparty { get; set; } = new();
    public DateTime CalculatedAtUtc { get; set; } = DateTime.UtcNow;
}
