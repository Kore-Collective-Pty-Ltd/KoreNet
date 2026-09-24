using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;

namespace KoreNet.Ledger.Core.Interfaces;

/// <summary>
/// Liquidity Facility service interface for Infinity/Omega principals.
/// </summary>
public interface ILiquidityFacilityService
{
    Task<LiquidityFacility> CreateFacilityAsync(CreateFacilityRequest request);
    Task<LiquidityFacility?> GetFacilityAsync(Guid facilityId);
    Task<LiquidityFacility?> GetFacilityByCodeAsync(string facilityCode);
    Task<List<LiquidityFacility>> GetActiveFacilitiesAsync();
    Task<List<LiquidityFacility>> GetFacilitiesByTypeAsync(LiquidityFacilityType type);
    Task<RecognizedLiquidityDeposit> RecognizeDepositAsync(Guid facilityId, RecognizeDepositRequest request);
    Task<FacilityDrawdown> DrawdownAsync(Guid facilityId, DrawdownRequest request);
    Task<FacilityDrawdown> RepayDrawdownAsync(Guid drawdownId, decimal amount, string repaidBy);
    Task<LiquidityFacility> FreezeFacilityAsync(Guid facilityId, string frozenBy, string reason);
    Task<LiquidityFacility> UnfreezeFacilityAsync(Guid facilityId, string unfrozenBy);
    Task<FacilityUtilizationReport> GetUtilizationReportAsync(Guid facilityId);
    Task<List<AgeingBucketReport>> GetAgeingReportAsync(Guid facilityId);
    Task<ExposureValidationResult> ValidateExposureAsync(Guid facilityId, string counterpartyId, decimal amount);
    Task UpdateExposureAsync(Guid facilityId, string counterpartyId, decimal exposureChange);
    Task<decimal> CalculateInterestAsync(Guid facilityId, DateTime fromDate, DateTime toDate);
    Task<FacilityPricingResult> CalculatePricingAsync(Guid facilityId, decimal amount, int tenorDays);
}

/// <summary>
/// Request to create a new liquidity facility.
/// </summary>
public class CreateFacilityRequest
{
    public string FacilityCode { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public LiquidityFacilityType FacilityType { get; set; }
    public Guid PrincipalInstitutionId { get; set; }
    public string PrincipalInstitutionName { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public decimal TotalLimit { get; set; }
    public decimal? SingleCounterpartyLimit { get; set; }
    public decimal? ConnectedCounterpartyLimit { get; set; }
    public decimal? DailyDrawdownLimit { get; set; }
    public FacilityPricing? Pricing { get; set; }
    public FacilityAgeing? Ageing { get; set; }
    public DateTime EffectiveDate { get; set; }
    public DateTime? ExpiryDate { get; set; }
    public string CreatedBy { get; set; } = string.Empty;
}

/// <summary>
/// Request to recognize a liquidity deposit.
/// </summary>
public class RecognizeDepositRequest
{
    public decimal Amount { get; set; }
    public string SourceAccountId { get; set; } = string.Empty;
    public string SourceAccountName { get; set; } = string.Empty;
    public string? ExternalReference { get; set; }
    public DateTime ValueDate { get; set; }
    public DateTime? MaturityDate { get; set; }
    public string RecognizedBy { get; set; } = string.Empty;
}

/// <summary>
/// Request to draw down from a facility.
/// </summary>
public class DrawdownRequest
{
    public decimal Amount { get; set; }
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyName { get; set; } = string.Empty;
    public string Purpose { get; set; } = string.Empty;
    public int TenorDays { get; set; }
    public DateTime? ExpectedRepaymentDate { get; set; }
    public string DrawnBy { get; set; } = string.Empty;
}

/// <summary>
/// Facility utilization report.
/// </summary>
public class FacilityUtilizationReport
{
    public Guid FacilityId { get; set; }
    public string FacilityCode { get; set; } = string.Empty;
    public decimal TotalLimit { get; set; }
    public decimal UtilizedAmount { get; set; }
    public decimal AvailableAmount { get; set; }
    public decimal UtilizationPercentage { get; set; }
    public int ActiveDrawdowns { get; set; }
    public int ActiveDeposits { get; set; }
    public decimal TotalDeposits { get; set; }
    public decimal TotalDrawdowns { get; set; }
    public decimal TotalRepayments { get; set; }
    public decimal NetPosition { get; set; }
    public Dictionary<string, decimal> ExposureByCounterparty { get; set; } = new();
    public DateTime ReportGeneratedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Ageing bucket report.
/// </summary>
public class AgeingBucketReport
{
    public string BucketName { get; set; } = string.Empty;
    public int FromDays { get; set; }
    public int ToDays { get; set; }
    public decimal Amount { get; set; }
    public int Count { get; set; }
    public decimal Percentage { get; set; }
    public bool IsOverdue { get; set; }
}

/// <summary>
/// Exposure validation result.
/// </summary>
public class ExposureValidationResult
{
    public bool IsValid { get; set; }
    public Guid FacilityId { get; set; }
    public string CounterpartyId { get; set; } = string.Empty;
    public decimal RequestedAmount { get; set; }
    public decimal CurrentExposure { get; set; }
    public decimal ProposedExposure { get; set; }
    public decimal SingleCounterpartyLimit { get; set; }
    public decimal AvailableHeadroom { get; set; }
    public List<string> Violations { get; set; } = new();
    public List<string> Warnings { get; set; } = new();
}

/// <summary>
/// Facility pricing result.
/// </summary>
public class FacilityPricingResult
{
    public Guid FacilityId { get; set; }
    public decimal Amount { get; set; }
    public int TenorDays { get; set; }
    public decimal BaseRate { get; set; }
    public decimal SpreadBps { get; set; }
    public decimal EffectiveRate { get; set; }
    public decimal InterestAmount { get; set; }
    public decimal CommitmentFee { get; set; }
    public decimal UtilizationFee { get; set; }
    public decimal TotalCost { get; set; }
    public string DayCountConvention { get; set; } = string.Empty;
    public DateTime CalculatedAtUtc { get; set; } = DateTime.UtcNow;
}
