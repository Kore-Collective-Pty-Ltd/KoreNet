namespace ALIE.Module.Models;

public sealed record LiquidityDecision
{
    public string DecisionId { get; init; } = string.Empty;
    public string TriggerId { get; init; } = string.Empty;
    public DecisionType Type { get; init; }
    public string AssetId { get; init; } = string.Empty;
    public string Rationale { get; init; } = string.Empty;
    public decimal ConfidenceScore { get; init; }
    public bool PolicyApproved { get; init; }
    public bool RiskApproved { get; init; }
    public bool ConstraintValidated { get; init; }
    public DecisionStatus Status { get; init; }
    public DateTime CreatedAt { get; init; } = DateTime.UtcNow;
    public string Signature { get; init; } = string.Empty;
    public string ApprovalChain { get; init; } = string.Empty;
    public Dictionary<string, object> Context { get; init; } = new();
}

public enum DecisionType
{
    RebalancePools,
    ThrottleFlows,
    RedirectSettlements,
    RequestLiquidityInjection,
    FreezeAsset,
    DowngradeAssetTier,
    InitiateDissolutionReview,
    AlertOps,
    OptimizeRouting,
    ShiftLiquidityCrossAsset,
    HedgeExposure,
    ReduceConcentrationRisk,
    SuspendTransfers,
    AdjustCollateral,
    ActivateEmergencyProtocol,
    RequestManualReview,
    ActivateFallbackRouting
}

public enum DecisionStatus
{
    Proposed,
    PolicyPending,
    RiskPending,
    Approved,
    Executing,
    Executed,
    RolledBack,
    Rejected,
    Failed
}
