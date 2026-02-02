// FinancialControlModels.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 6: Financial Control Plane
// Revenue recognition, Fee accrual, Interest engines, Transfer pricing, Intercompany settlement
// Invariant: No profit recognition may reduce systemic survivability

using System;
using System.Collections.Generic;
using System.Security.Cryptography;

namespace Common.Fabric.FinancialControlPlane.Models;

#region Enums

public enum RevenueRecognitionStatus
{
    Pending,
    Recognized,
    Deferred,
    Reversed,
    Disputed
}

public enum FeeType
{
    Transaction,
    Management,
    Performance,
    Custody,
    Advisory,
    Platform,
    Interchange,
    FX,
    Wire,
    Subscription
}

public enum InterestCalculationMethod
{
    Simple,
    Compound,
    ActualActual,
    Actual360,
    Actual365,
    ThirtyThreeSixty
}

public enum TransferPricingMethod
{
    ComparableUncontrolledPrice,
    ResalePriceMinus,
    CostPlus,
    TransactionalNetMargin,
    ProfitSplit
}

#endregion

#region Revenue Recognition Models

public class RevenueRecognitionState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalRevenue { get; set; }
    public decimal RecognizedRevenue { get; set; }
    public decimal DeferredRevenue { get; set; }
    public decimal UnbilledRevenue { get; set; }
    
    public List<RevenueStream> RevenueStreams { get; set; } = new();
    public List<RevenueRecognitionEvent> RecentEvents { get; set; } = new();
    
    public bool AllRevenueProperlyRecognized { get; set; }
    public bool SurvivabilityImpactAssessed { get; set; }
}

public class RevenueStream
{
    public string StreamId { get; set; } = string.Empty;
    public string StreamName { get; set; } = string.Empty;
    public string StreamType { get; set; } = string.Empty;
    public decimal TotalAmount { get; set; }
    public decimal RecognizedAmount { get; set; }
    public decimal DeferredAmount { get; set; }
    public string RecognitionPolicy { get; set; } = string.Empty;
}

public class RevenueRecognitionEvent
{
    public string EventId { get; set; } = string.Empty;
    public DateTime EventDate { get; set; }
    public string StreamId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public RevenueRecognitionStatus Status { get; set; }
    public string Reason { get; set; } = string.Empty;
}

#endregion

#region Fee Accrual Models

public class FeeAccrualState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalAccruedFees { get; set; }
    public decimal TotalCollectedFees { get; set; }
    public decimal TotalOutstandingFees { get; set; }
    
    public List<FeeSchedule> FeeSchedules { get; set; } = new();
    public List<FeeAccrual> Accruals { get; set; } = new();
    public Dictionary<FeeType, decimal> FeesByType { get; set; } = new();
}

public class FeeSchedule
{
    public string ScheduleId { get; set; } = string.Empty;
    public string ScheduleName { get; set; } = string.Empty;
    public FeeType FeeType { get; set; }
    public decimal Rate { get; set; }
    public string RateBasis { get; set; } = string.Empty;
    public decimal MinimumFee { get; set; }
    public decimal MaximumFee { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime EffectiveDate { get; set; }
    public DateTime? ExpiryDate { get; set; }
}

public class FeeAccrual
{
    public string AccrualId { get; set; } = string.Empty;
    public string ScheduleId { get; set; } = string.Empty;
    public FeeType FeeType { get; set; }
    public decimal AccruedAmount { get; set; }
    public decimal CollectedAmount { get; set; }
    public decimal OutstandingAmount { get; set; }
    public DateTime AccrualDate { get; set; }
    public DateTime? CollectionDate { get; set; }
    public string ClientId { get; set; } = string.Empty;
}

#endregion

#region Interest Engine Models

public class InterestEngineState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalInterestIncome { get; set; }
    public decimal TotalInterestExpense { get; set; }
    public decimal NetInterestIncome { get; set; }
    public decimal NetInterestMargin { get; set; }
    
    public List<InterestRate> ActiveRates { get; set; } = new();
    public List<InterestAccrual> Accruals { get; set; } = new();
}

public class InterestRate
{
    public string RateId { get; set; } = string.Empty;
    public string RateName { get; set; } = string.Empty;
    public string RateType { get; set; } = string.Empty;
    public decimal Rate { get; set; }
    public decimal Spread { get; set; }
    public string BenchmarkRate { get; set; } = string.Empty;
    public InterestCalculationMethod CalculationMethod { get; set; }
    public DateTime EffectiveDate { get; set; }
    public DateTime? ExpiryDate { get; set; }
}

public class InterestAccrual
{
    public string AccrualId { get; set; } = string.Empty;
    public string AccountId { get; set; } = string.Empty;
    public decimal Principal { get; set; }
    public decimal Rate { get; set; }
    public decimal AccruedInterest { get; set; }
    public DateTime AccrualStartDate { get; set; }
    public DateTime AccrualEndDate { get; set; }
    public int DaysAccrued { get; set; }
    public InterestCalculationMethod Method { get; set; }
}

#endregion

#region Transfer Pricing Models

public class TransferPricingState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public List<TransferPricingPolicy> Policies { get; set; } = new();
    public List<IntercompanyTransaction> Transactions { get; set; } = new();
    public decimal TotalIntercompanyVolume { get; set; }
    public bool AllTransactionsArmLength { get; set; }
}

public class TransferPricingPolicy
{
    public string PolicyId { get; set; } = string.Empty;
    public string PolicyName { get; set; } = string.Empty;
    public TransferPricingMethod Method { get; set; }
    public string Description { get; set; } = string.Empty;
    public List<string> ApplicableEntities { get; set; } = new();
    public List<string> ApplicableProducts { get; set; } = new();
    public decimal MarkupPercent { get; set; }
    public DateTime EffectiveDate { get; set; }
}

public class IntercompanyTransaction
{
    public string TransactionId { get; set; } = string.Empty;
    public string FromEntityId { get; set; } = string.Empty;
    public string ToEntityId { get; set; } = string.Empty;
    public string TransactionType { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string PolicyId { get; set; } = string.Empty;
    public bool IsArmLength { get; set; }
    public DateTime TransactionDate { get; set; }
}

#endregion

#region Intercompany Settlement Models

public class IntercompanySettlementState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public decimal TotalIntercompanyReceivables { get; set; }
    public decimal TotalIntercompanyPayables { get; set; }
    public decimal NetIntercompanyPosition { get; set; }
    
    public List<IntercompanyBalance> Balances { get; set; } = new();
    public List<IntercompanySettlement> PendingSettlements { get; set; } = new();
    public bool AllBalancesReconciled { get; set; }
}

public class IntercompanyBalance
{
    public string BalanceId { get; set; } = string.Empty;
    public string Entity1Id { get; set; } = string.Empty;
    public string Entity2Id { get; set; } = string.Empty;
    public decimal Entity1Owes { get; set; }
    public decimal Entity2Owes { get; set; }
    public decimal NetBalance { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime AsOfDate { get; set; }
    public bool IsReconciled { get; set; }
}

public class IntercompanySettlement
{
    public string SettlementId { get; set; } = string.Empty;
    public string FromEntityId { get; set; } = string.Empty;
    public string ToEntityId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public DateTime ScheduledDate { get; set; }
    public DateTime? SettledDate { get; set; }
    public string Status { get; set; } = string.Empty;
}

#endregion

#region Financial Control Plane State

public class FinancialControlPlaneState
{
    public string StateId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public string Version { get; set; } = "7.7.7";
    
    public RevenueRecognitionState RevenueState { get; set; } = new();
    public FeeAccrualState FeeState { get; set; } = new();
    public InterestEngineState InterestState { get; set; } = new();
    public TransferPricingState TransferPricingState { get; set; } = new();
    public IntercompanySettlementState IntercompanyState { get; set; } = new();
    
    public decimal TotalProfitBeforeSurvivabilityCheck { get; set; }
    public decimal SurvivabilityReserve { get; set; }
    public decimal DistributableProfit { get; set; }
    public bool ProfitRecognitionSafe { get; set; }
    
    public List<FinancialControlAlert> Alerts { get; set; } = new();
}

public class FinancialControlAlert
{
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant();
    public string AlertType { get; set; } = string.Empty;
    public string Description { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime DetectedAt { get; set; } = DateTime.UtcNow;
    public List<string> RecommendedActions { get; set; } = new();
}

#endregion
