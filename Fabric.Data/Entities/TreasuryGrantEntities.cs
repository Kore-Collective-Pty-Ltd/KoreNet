using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Development grant — durable replacement for DevelopmentGrantEngine._grants.
/// Milestones and disbursements are child rows so per-item updates are durable.
/// </summary>
[Table("TreasuryGrants")]
public class TreasuryGrantEntity
{
    [Key][MaxLength(64)]
    public string GrantId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string GrantType { get; set; } = string.Empty;

    [Required][MaxLength(500)]
    public string Title { get; set; } = string.Empty;

    public string Description { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string ApplicantId { get; set; } = string.Empty;

    [MaxLength(256)]
    public string ApplicantName { get; set; } = string.Empty;

    [Column(TypeName = "decimal(18,8)")]
    public decimal RequestedAmount { get; set; }

    [Column(TypeName = "decimal(18,8)")]
    public decimal ApprovedAmount { get; set; }

    [MaxLength(8)]
    public string Currency { get; set; } = "USD";

    /// <summary>GrantStatus enum name.</summary>
    [Required][MaxLength(32)]
    public string Status { get; set; } = "Draft";

    /// <summary>AllocationSegment enum name.</summary>
    [Required][MaxLength(64)]
    public string Segment { get; set; } = string.Empty;

    /// <summary>DisbursementSchedule enum name.</summary>
    [MaxLength(64)]
    public string DisbursementSchedule { get; set; } = string.Empty;

    public string EvaluationCriteria { get; set; } = string.Empty;
    public double CostOfCapitalRate { get; set; }

    /// <summary>CostOfCapitalMethod enum name.</summary>
    [MaxLength(64)]
    public string CostMethod { get; set; } = string.Empty;

    public DateTime ApplicationDateUtc { get; set; }
    public DateTime? ApprovalDateUtc { get; set; }
    public DateTime? CompletionDateUtc { get; set; }

    [MaxLength(128)]
    public string ApprovedBy { get; set; } = string.Empty;

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Grant milestone — child of TreasuryGrant; individually completable.
/// </summary>
[Table("TreasuryGrantMilestones")]
public class TreasuryGrantMilestoneEntity
{
    [Key][MaxLength(80)]
    public string MilestoneId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string GrantId { get; set; } = string.Empty;

    [Required][MaxLength(500)]
    public string Title { get; set; } = string.Empty;

    public string Description { get; set; } = string.Empty;
    public int SequenceNumber { get; set; }

    [Column(TypeName = "decimal(18,8)")]
    public decimal AllocatedAmount { get; set; }

    public double CompletionPercentage { get; set; }
    public bool IsCompleted { get; set; }
    public DateTime? TargetDateUtc { get; set; }
    public DateTime? CompletedDateUtc { get; set; }

    public string DeliverablesJson { get; set; } = "[]";

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Grant disbursement — append-only financial record; never updated.
/// </summary>
[Table("TreasuryGrantDisbursements")]
public class TreasuryGrantDisbursementEntity
{
    [Key][MaxLength(80)]
    public string DisbursementId { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string GrantId { get; set; } = string.Empty;

    [MaxLength(80)]
    public string MilestoneId { get; set; } = string.Empty;

    [Column(TypeName = "decimal(18,8)")]
    public decimal Amount { get; set; }

    [MaxLength(8)]
    public string Currency { get; set; } = "USD";

    public DateTime DisbursedAtUtc { get; set; }

    [MaxLength(256)]
    public string DisbursedTo { get; set; } = string.Empty;

    [MaxLength(128)]
    public string TransactionReference { get; set; } = string.Empty;

    [MaxLength(128)]
    public string ApprovedBy { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Allocation budget for a fiscal period — replaces
/// AllocationSegmentationEngine._budgets. The period→budget map is replaced by
/// a unique index on FiscalPeriod.
/// </summary>
[Table("TreasuryAllocationBudgets")]
public class TreasuryAllocationBudgetEntity
{
    [Key][MaxLength(64)]
    public string BudgetId { get; set; } = string.Empty;

    [Required][MaxLength(32)]
    public string FiscalPeriod { get; set; } = string.Empty;

    [Column(TypeName = "decimal(18,8)")]
    public decimal TotalBudget { get; set; }

    [MaxLength(8)]
    public string Currency { get; set; } = "USD";

    [Column(TypeName = "decimal(18,8)")]
    public decimal TotalAllocated { get; set; }

    [Column(TypeName = "decimal(18,8)")]
    public decimal TotalDisbursed { get; set; }

    [Column(TypeName = "decimal(18,8)")]
    public decimal RemainingBudget { get; set; }

    public DateTime CreatedAtUtc { get; set; }

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Per-segment allocation line — composite key (BudgetId, Segment);
/// disbursed/remaining/grant-count mutated by RecordSegmentDisbursement.
/// </summary>
[Table("TreasuryAllocationLines")]
public class TreasuryAllocationLineEntity
{
    [Required][MaxLength(64)]
    public string BudgetId { get; set; } = string.Empty;

    /// <summary>AllocationSegment enum name. Part of composite key.</summary>
    [Required][MaxLength(64)]
    public string Segment { get; set; } = string.Empty;

    public double AllocationPercentage { get; set; }

    [Column(TypeName = "decimal(18,8)")]
    public decimal AllocatedAmount { get; set; }

    [Column(TypeName = "decimal(18,8)")]
    public decimal DisbursedAmount { get; set; }

    [Column(TypeName = "decimal(18,8)")]
    public decimal RemainingAmount { get; set; }

    public int GrantCount { get; set; }

    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Cost-of-capital calculation record — append-only history replacing
/// CostOfCapitalEngine._calculations.
/// </summary>
[Table("TreasuryCostOfCapitalCalculations")]
public class TreasuryCostOfCapitalEntity
{
    [Key][MaxLength(80)]
    public string CalculationId { get; set; } = string.Empty;

    /// <summary>CostOfCapitalMethod enum name.</summary>
    [Required][MaxLength(64)]
    public string Method { get; set; } = string.Empty;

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
    public DateTime CalculatedAtUtc { get; set; }

    [MaxLength(128)]
    public string GenesisAnchorHash { get; set; } = string.Empty;

    public string InputParametersJson { get; set; } = "{}";
    public string MetadataJson { get; set; } = "{}";
}

/// <summary>
/// Durable grant-engine configuration (singleton row "default") — replaces the
/// mutable in-process GrantEngineConfiguration field. Also carries the grant
/// ID sequence counter so IDs stay unique across pods.
/// </summary>
[Table("TreasuryGrantEngineConfig")]
public class TreasuryGrantConfigEntity
{
    [Key][MaxLength(64)]
    public string ConfigKey { get; set; } = "default";

    [Column(TypeName = "decimal(18,8)")]
    public decimal MaxGrantAmount { get; set; } = 10_000_000m;

    [Column(TypeName = "decimal(18,8)")]
    public decimal MinGrantAmount { get; set; } = 1_000m;

    public int MaxMilestones { get; set; } = 20;
    public double DefaultCostOfCapitalRate { get; set; } = 0.08;
    public double DefaultSupermajorityThreshold { get; set; } = 0.667;
    public int MaxDisbursementsPerGrant { get; set; } = 50;
    public int GrantSequence { get; set; }

    public string DefaultSegmentPercentagesJson { get; set; } = "{}";
    public string MetadataJson { get; set; } = "{}";
    public DateTime UpdatedAtUtc { get; set; }
}
