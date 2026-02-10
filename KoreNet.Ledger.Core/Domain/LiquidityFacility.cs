using KoreNet.Ledger.Core.Enums;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Domain;

/// <summary>
/// Liquidity facility representing Infinity/Omega as balance-sheet principals.
/// Manages exposure limits, pricing, and ageing for recognized liquidity deposits.
/// </summary>
public class LiquidityFacility
{
    /// <summary>Unique identifier for this facility</summary>
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    
    /// <summary>Facility code (e.g., INFINITY-001, OMEGA-SOVEREIGN-001)</summary>
    public string FacilityCode { get; set; } = string.Empty;
    
    /// <summary>Facility name</summary>
    public string Name { get; set; } = string.Empty;
    
    /// <summary>Facility type</summary>
    public LiquidityFacilityType FacilityType { get; set; }
    
    /// <summary>Principal institution ID</summary>
    public string PrincipalInstitutionId { get; set; } = string.Empty;
    
    /// <summary>Principal institution name</summary>
    public string PrincipalInstitutionName { get; set; } = string.Empty;
    
    /// <summary>Currency of the facility</summary>
    public string Currency { get; set; } = "USD";
    
    /// <summary>Total facility limit</summary>
    public decimal TotalLimit { get; set; }
    
    /// <summary>Current utilized amount</summary>
    public decimal UtilizedAmount { get; set; }
    
    /// <summary>Available amount (TotalLimit - UtilizedAmount)</summary>
    public decimal AvailableAmount => TotalLimit - UtilizedAmount;
    
    /// <summary>Utilization percentage</summary>
    public decimal UtilizationPercentage => TotalLimit > 0 ? (UtilizedAmount / TotalLimit) * 100 : 0;
    
    /// <summary>Exposure limit for single counterparty</summary>
    public decimal SingleCounterpartyLimit { get; set; }
    
    /// <summary>Exposure limit for connected counterparties</summary>
    public decimal ConnectedCounterpartyLimit { get; set; }
    
    /// <summary>Daily drawdown limit</summary>
    public decimal DailyDrawdownLimit { get; set; }
    
    /// <summary>Current daily drawdown</summary>
    public decimal CurrentDailyDrawdown { get; set; }
    
    /// <summary>Pricing model</summary>
    public FacilityPricing Pricing { get; set; } = new();
    
    /// <summary>Ageing configuration</summary>
    public FacilityAgeing Ageing { get; set; } = new();
    
    /// <summary>Whether the facility is active</summary>
    public bool IsActive { get; set; } = true;
    
    /// <summary>Whether the facility is frozen</summary>
    public bool IsFrozen { get; set; }
    
    /// <summary>Reason for freeze if frozen</summary>
    public string? FreezeReason { get; set; }
    
    /// <summary>Timestamp when facility was frozen</summary>
    public DateTime? FrozenAtUtc { get; set; }
    
    /// <summary>User who froze the facility</summary>
    public string? FrozenBy { get; set; }
    
    /// <summary>Effective date of the facility</summary>
    public DateTime EffectiveDate { get; set; }
    
    /// <summary>Expiry date of the facility</summary>
    public DateTime? ExpiryDate { get; set; }
    
    /// <summary>Timestamp when facility was created</summary>
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    
    /// <summary>Timestamp when facility was last modified</summary>
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    
    /// <summary>User/system that created the facility</summary>
    public string CreatedBy { get; set; } = string.Empty;
    
    /// <summary>User/system that last modified the facility</summary>
    public string ModifiedBy { get; set; } = string.Empty;
    
    /// <summary>List of recognized liquidity deposits</summary>
    public List<RecognizedLiquidityDeposit> Deposits { get; set; } = new();
    
    /// <summary>List of drawdowns from this facility</summary>
    public List<FacilityDrawdown> Drawdowns { get; set; } = new();
    
    /// <summary>Exposure tracking</summary>
    public List<CounterpartyExposure> Exposures { get; set; } = new();
}

/// <summary>
/// Pricing model for a liquidity facility.
/// </summary>
public class FacilityPricing
{
    /// <summary>Base rate (e.g., SOFR, EURIBOR)</summary>
    public string BaseRate { get; set; } = "SOFR";
    
    /// <summary>Current base rate value</summary>
    public decimal BaseRateValue { get; set; }
    
    /// <summary>Spread over base rate (basis points)</summary>
    public decimal SpreadBps { get; set; }
    
    /// <summary>Commitment fee (basis points on undrawn)</summary>
    public decimal CommitmentFeeBps { get; set; }
    
    /// <summary>Utilization fee (basis points when utilization > threshold)</summary>
    public decimal UtilizationFeeBps { get; set; }
    
    /// <summary>Utilization threshold for fee</summary>
    public decimal UtilizationFeeThreshold { get; set; } = 50;
    
    /// <summary>Arrangement fee (one-time)</summary>
    public decimal ArrangementFee { get; set; }
    
    /// <summary>Annual facility fee</summary>
    public decimal AnnualFacilityFee { get; set; }
    
    /// <summary>Day count convention (ACT/360, ACT/365, 30/360)</summary>
    public string DayCountConvention { get; set; } = "ACT/360";
    
    /// <summary>Interest calculation frequency</summary>
    public string InterestFrequency { get; set; } = "MONTHLY";
    
    /// <summary>Effective all-in rate</summary>
    public decimal EffectiveRate => BaseRateValue + (SpreadBps / 10000);
}

/// <summary>
/// Ageing configuration for a liquidity facility.
/// </summary>
public class FacilityAgeing
{
    /// <summary>Maximum tenor in days</summary>
    public int MaxTenorDays { get; set; } = 365;
    
    /// <summary>Grace period in days</summary>
    public int GracePeriodDays { get; set; } = 5;
    
    /// <summary>Penalty rate for overdue (basis points)</summary>
    public decimal OverduePenaltyBps { get; set; } = 200;
    
    /// <summary>Ageing buckets for reporting</summary>
    public List<AgeingBucket> Buckets { get; set; } = new()
    {
        new AgeingBucket { Name = "Current", MinDays = 0, MaxDays = 30 },
        new AgeingBucket { Name = "30-60 Days", MinDays = 31, MaxDays = 60 },
        new AgeingBucket { Name = "60-90 Days", MinDays = 61, MaxDays = 90 },
        new AgeingBucket { Name = "90-180 Days", MinDays = 91, MaxDays = 180 },
        new AgeingBucket { Name = "180+ Days", MinDays = 181, MaxDays = int.MaxValue }
    };
}

/// <summary>
/// Ageing bucket for facility reporting.
/// </summary>
public class AgeingBucket
{
    public string Name { get; set; } = string.Empty;
    public string BucketName { get => Name; set => Name = value; }
    public int MinDays { get; set; }
    public int MaxDays { get; set; }
    public int FromDays { get => MinDays; set => MinDays = value; }
    public int ToDays { get => MaxDays; set => MaxDays = value; }
    public decimal Amount { get; set; }
    public int Count { get; set; }
}

/// <summary>
/// Recognized liquidity deposit in a facility.
/// </summary>
public class RecognizedLiquidityDeposit
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid FacilityId { get; set; }
    public string DepositReference { get; set; } = string.Empty;
    public string DepositorId { get; set; } = string.Empty;
    public string DepositorName { get; set; } = string.Empty;
    public string SourceAccountId { get; set; } = string.Empty;
    public string SourceAccountName { get; set; } = string.Empty;
    public string? ExternalReference { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime DepositDate { get; set; }
    public DateTime? ValueDate { get; set; }
    public DateTime MaturityDate { get; set; }
    public RecognitionState RecognitionState { get; set; } = RecognitionState.PENDING;
    public DateTime? RecognizedAtUtc { get; set; }
    public string? RecognizedBy { get; set; }
    public decimal InterestRate { get; set; }
    public decimal AccruedInterest { get; set; }
    public bool IsRollover { get; set; }
    public bool IsActive { get; set; } = true;
    public Guid? PreviousDepositId { get; set; }
    public string? LickSignature { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
}

/// <summary>
/// Drawdown status for tracking lifecycle.
/// </summary>
public enum DrawdownStatus
{
    PENDING = 0,
    ACTIVE = 1,
    PARTIALLY_REPAID = 2,
    REPAID = 3,
    DEFAULTED = 4,
    WRITTEN_OFF = 5
}

/// <summary>
/// Drawdown from a liquidity facility.
/// </summary>
public class FacilityDrawdown
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid FacilityId { get; set; }
    public string DrawdownReference { get; set; } = string.Empty;
    public string BorrowerId { get; set; } = string.Empty;
    public string BorrowerName { get; set; } = string.Empty;
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyName { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime DrawdownDate { get; set; }
    public DateTime RepaymentDate { get; set; }
    public DateTime? ExpectedRepaymentDate { get; set; }
    public DateTime? ActualRepaymentDate { get; set; }
    public DateTime? LastRepaymentDate { get; set; }
    public int TenorDays { get; set; }
    public decimal InterestRate { get; set; }
    public decimal AccruedInterest { get; set; }
    public decimal RepaidAmount { get; set; }
    public decimal OutstandingAmount { get; set; }
    public DrawdownStatus Status { get; set; } = DrawdownStatus.PENDING;
    public bool IsRepaid { get; set; }
    public DateTime? RepaidAtUtc { get; set; }
    public string Purpose { get; set; } = string.Empty;
    public string? DrawnBy { get; set; }
    public Guid? LinkedEntryId { get; set; }
    public string? LickSignature { get; set; }
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ModifiedAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime? MaturityDate { get; set; }
}

/// <summary>
/// Counterparty exposure tracking.
/// </summary>
public class CounterpartyExposure
{
    public Guid Id { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16));
    public Guid FacilityId { get; set; }
    public string CounterpartyId { get; set; } = string.Empty;
    public string CounterpartyName { get; set; } = string.Empty;
    public string CounterpartyType { get; set; } = string.Empty;
    public string Currency { get; set; } = "USD";
    public decimal CurrentExposure { get; set; }
    public decimal PotentialExposure { get; set; }
    public decimal ExposureLimit { get; set; }
    public decimal UtilizationPercentage { get; set; }
    public bool IsBreached => CurrentExposure > ExposureLimit;
    public DateTime LastUpdatedUtc { get; set; } = DateTime.UtcNow;
    public string? RiskRating { get; set; }
    public List<string> ConnectedCounterpartyIds { get; set; } = new();
}
