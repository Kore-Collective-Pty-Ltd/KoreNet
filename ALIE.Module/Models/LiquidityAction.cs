namespace ALIE.Module.Models;

public sealed record LiquidityAction
{
    public string ActionId { get; init; } = string.Empty;
    public string DecisionId { get; init; } = string.Empty;
    public InterventionAction ActionType { get; init; }
    public string AssetId { get; init; } = string.Empty;
    public string TargetEntity { get; init; } = string.Empty;
    public Dictionary<string, object> Parameters { get; init; } = new();
    public ActionStatus Status { get; init; }
    public bool IsReversible { get; init; }
    public string RollbackPlan { get; init; } = string.Empty;
    public DateTime ExecutedAt { get; init; }
    public DateTime? RolledBackAt { get; init; }
    public string ExecutionSignature { get; init; } = string.Empty;
    public string AuditTraceId { get; init; } = string.Empty;
    public List<string> ValidationResults { get; init; } = new();
}

public enum InterventionAction
{
    RebalancePool,
    ThrottleFlow,
    RedirectSettlement,
    InjectLiquidity,
    FreezeAsset,
    UnfreezeAsset,
    DowngradeAssetTier,
    UpgradeAssetTier,
    InitiateDissolutionReview,
    AlertOperations,
    ActivateFallbackRouting,
    SuspendTransfers,
    ResumeTransfers,
    FreezeMint,
    RequestManualReview,
    AdjustCollateral,
    HedgeExposure,
    ActivateEmergencyProtocol
}

public enum ActionStatus
{
    Pending,
    Validating,
    Executing,
    Completed,
    Failed,
    RolledBack,
    Cancelled
}
