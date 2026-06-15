using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

namespace KoreNet.TreasuryGrant.Models
{
    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum GrantType
    {
        InfrastructureDevelopment,
        TechnologyResearch,
        GovernanceCapacity,
        EconomicDevelopment,
        EducationTraining,
        HealthcareWellbeing,
        EnvironmentalSustainability,
        CulturalPreservation,
        DigitalInclusion,
        EmergencyRelief
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum GrantStatus
    {
        Draft,
        Submitted,
        UnderReview,
        Approved,
        Funded,
        InProgress,
        Completed,
        Suspended,
        Cancelled,
        Closed
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum AllocationSegment
    {
        CoreInfrastructure,
        SovereignGovernance,
        EconomicDevelopment,
        SocialServices,
        TechnologyInnovation,
        OperationalReserve,
        EmergencyFund,
        DebtService,
        PartnerDevelopment,
        Contingency
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum DisbursementSchedule
    {
        Upfront,
        Monthly,
        Quarterly,
        SemiAnnual,
        Annual,
        MilestoneBased,
        CompletionBased
    }

    [JsonConverter(typeof(JsonStringEnumConverter))]
    public enum CostOfCapitalMethod
    {
        WeightedAverageCostOfCapital,
        RiskFreeRatePlusSpread,
        InternalRateOfReturn,
        HurdleRate,
        OpportunityCost,
        SocialDiscountRate
    }

    public class Grant
    {
        [Required]
        public string GrantId { get; set; } = string.Empty;

        [Required]
        public GrantType GrantType { get; set; }

        [Required]
        public string Title { get; set; } = string.Empty;

        public string Description { get; set; } = string.Empty;

        [Required]
        public string ApplicantId { get; set; } = string.Empty;

        public string ApplicantName { get; set; } = string.Empty;

        [Required]
        public decimal RequestedAmount { get; set; }

        public decimal ApprovedAmount { get; set; }

        [Required]
        public string Currency { get; set; } = "USD";

        public GrantStatus Status { get; set; } = GrantStatus.Draft;

        public AllocationSegment Segment { get; set; }

        public DisbursementSchedule DisbursementSchedule { get; set; } = DisbursementSchedule.MilestoneBased;

        public List<GrantMilestone> Milestones { get; set; } = new();

        public List<GrantDisbursement> Disbursements { get; set; } = new();

        public string EvaluationCriteria { get; set; } = string.Empty;

        public double CostOfCapitalRate { get; set; }

        public CostOfCapitalMethod CostMethod { get; set; } = CostOfCapitalMethod.WeightedAverageCostOfCapital;

        public DateTime ApplicationDate { get; set; } = DateTime.UtcNow;

        public DateTime? ApprovalDate { get; set; }

        public DateTime? CompletionDate { get; set; }

        public string ApprovedBy { get; set; } = string.Empty;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class GrantMilestone
    {
        [Required]
        public string MilestoneId { get; set; } = string.Empty;

        [Required]
        public string Title { get; set; } = string.Empty;

        public string Description { get; set; } = string.Empty;

        public int SequenceNumber { get; set; }

        public decimal AllocatedAmount { get; set; }

        public double CompletionPercentage { get; set; }

        public bool IsCompleted { get; set; }

        public DateTime? TargetDate { get; set; }

        public DateTime? CompletedDate { get; set; }

        public List<string> Deliverables { get; set; } = new();

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class GrantDisbursement
    {
        [Required]
        public string DisbursementId { get; set; } = string.Empty;

        [Required]
        public string GrantId { get; set; } = string.Empty;

        public string MilestoneId { get; set; } = string.Empty;

        [Required]
        public decimal Amount { get; set; }

        [Required]
        public string Currency { get; set; } = "USD";

        public DateTime DisbursedAt { get; set; } = DateTime.UtcNow;

        public string DisbursedTo { get; set; } = string.Empty;

        public string TransactionReference { get; set; } = string.Empty;

        public string ApprovedBy { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class AllocationBudget
    {
        [Required]
        public string BudgetId { get; set; } = string.Empty;

        [Required]
        public string FiscalPeriod { get; set; } = string.Empty;

        [Required]
        public decimal TotalBudget { get; set; }

        [Required]
        public string Currency { get; set; } = "USD";

        public List<AllocationLine> Allocations { get; set; } = new();

        public decimal TotalAllocated { get; set; }

        public decimal TotalDisbursed { get; set; }

        public decimal RemainingBudget { get; set; }

        public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class AllocationLine
    {
        [Required]
        public AllocationSegment Segment { get; set; }

        [Required]
        public decimal AllocatedAmount { get; set; }

        public double AllocationPercentage { get; set; }

        public decimal DisbursedAmount { get; set; }

        public decimal RemainingAmount { get; set; }

        public int GrantCount { get; set; }

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class CostOfCapitalResult
    {
        [Required]
        public string CalculationId { get; set; } = string.Empty;

        [Required]
        public CostOfCapitalMethod Method { get; set; }

        public double RiskFreeRate { get; set; }

        public double CreditSpread { get; set; }

        public double EquityRiskPremium { get; set; }

        public double DebtWeight { get; set; }

        public double EquityWeight { get; set; }

        public double CostOfDebt { get; set; }

        public double CostOfEquity { get; set; }

        public double TaxRate { get; set; }

        public double SocialDiscountRate { get; set; }

        public double CalculatedRate { get; set; }

        public string RateDescription { get; set; } = string.Empty;

        public DateTime CalculatedAt { get; set; } = DateTime.UtcNow;

        public string GenesisAnchorHash { get; set; } = string.Empty;

        public Dictionary<string, string> InputParameters { get; set; } = new();

        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class GrantEngineConfiguration
    {
        public decimal MaxGrantAmount { get; set; } = 10_000_000m;

        public decimal MinGrantAmount { get; set; } = 1_000m;

        public int MaxMilestones { get; set; } = 20;

        public double DefaultCostOfCapitalRate { get; set; } = 0.08;

        public double DefaultSupermajorityThreshold { get; set; } = 0.667;

        public int MaxDisbursementsPerGrant { get; set; } = 50;

        public Dictionary<AllocationSegment, double> DefaultSegmentPercentages { get; set; } = new()
        {
            [AllocationSegment.CoreInfrastructure] = 0.25,
            [AllocationSegment.SovereignGovernance] = 0.15,
            [AllocationSegment.EconomicDevelopment] = 0.15,
            [AllocationSegment.SocialServices] = 0.10,
            [AllocationSegment.TechnologyInnovation] = 0.10,
            [AllocationSegment.OperationalReserve] = 0.08,
            [AllocationSegment.EmergencyFund] = 0.05,
            [AllocationSegment.DebtService] = 0.05,
            [AllocationSegment.PartnerDevelopment] = 0.05,
            [AllocationSegment.Contingency] = 0.02
        };

        public Dictionary<string, string> Metadata { get; set; } = new();
    }
}
