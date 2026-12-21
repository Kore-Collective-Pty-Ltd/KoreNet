using System.Text.Json;

namespace Fabric.Data.Data.Models;

/// <summary>
/// Shared JSON options used to serialize/deserialize the ALIE <c>Document</c> columns
/// (migrated from <c>ALIE.Module.Data.AlieDbContext.DocumentJson</c>).
/// </summary>
public static class AlieJson
{
    public static readonly JsonSerializerOptions DocumentJson = new(JsonSerializerDefaults.Web);
}

/// <summary>
/// EF Core persistence entities for the ALIE (Autonomous Liquidity Intelligence
/// Engine) module — migrated from ALIE.Module's private schema into the shared
/// Fabric store. Each entity carries indexed scalar columns for query/filtering
/// plus a <c>Document</c> column holding the full JSON-serialized domain record.
/// </summary>
public sealed class LiquiditySignalEntity
{
    public string SignalId { get; set; } = string.Empty;
    public string AssetId { get; set; } = string.Empty;
    public SignalType Type { get; set; }
    public string Source { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; }
    public string DeduplicationKey { get; set; } = string.Empty;
    public string Document { get; set; } = string.Empty;
}

public sealed class LiquidityStrategyEntity
{
    public string StrategyId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public StrategyType Type { get; set; }
    public bool IsActive { get; set; }
    public DateTime CreatedAt { get; set; }
    public string Document { get; set; } = string.Empty;
}

public sealed class LiquidityDecisionEntity
{
    public string DecisionId { get; set; } = string.Empty;
    public string AssetId { get; set; } = string.Empty;
    public DecisionStatus Status { get; set; }
    public DateTime CreatedAt { get; set; }
    public string Document { get; set; } = string.Empty;
}

public sealed class LiquidityActionEntity
{
    public string ActionId { get; set; } = string.Empty;
    public string DecisionId { get; set; } = string.Empty;
    public string AssetId { get; set; } = string.Empty;
    public ActionStatus Status { get; set; }
    public DateTime ExecutedAt { get; set; }
    public string Document { get; set; } = string.Empty;
}

public sealed class LiquidityReportEntity
{
    public string ReportId { get; set; } = string.Empty;
    public ReportType Type { get; set; }
    public DateTime GeneratedAt { get; set; }
    public string Document { get; set; } = string.Empty;
}

/// <summary>
/// ALIE report-subscription entity. Prefixed with <c>Alie</c> because
/// <c>Fabric.Data.Entities.CorePlatform.ReportSubscriptionEntity</c> already
/// exists in the shared model.
/// </summary>
public sealed class AlieReportSubscriptionEntity
{
    public string SubscriptionId { get; set; } = string.Empty;
    public string SubscriberId { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime CreatedAt { get; set; }
    public string Document { get; set; } = string.Empty;
}

/// <summary>
/// Sovereign liquidity objective registered through ALIE's v1 objectives API.
/// The full payload is persisted verbatim in <see cref="Document"/>; scalar
/// fields are the indexed projection used for listing and health reporting.
/// </summary>
public sealed class LiquidityObjectiveEntity
{
    public string ObjectiveId { get; set; } = string.Empty;
    public string Entity { get; set; } = string.Empty;
    public string Currency { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime RegisteredAt { get; set; }
    public DateTime UpdatedAt { get; set; }
    public string IdempotencyKey { get; set; } = string.Empty;
    public string Document { get; set; } = string.Empty;
}

// ── Enums referenced by the ALIE entities (moved verbatim from ALIE.Module.Models
//    so the persistence layer can compile without referencing the module). ──

public enum SignalType
{
    AssetLiquidityLevel,
    PoolDepth,
    Spread,
    Velocity,
    TransferFlow,
    SettlementThroughput,
    RedemptionPressure,
    MintRate,
    BurnRate,
    LedgerDrift,
    CrossRailLatency,
    TreasuryBalance,
    EntityExposure,
    VolatilityIndex,
    CongestionIndex
}

public enum StrategyType
{
    YieldOptimization,
    TreasuryBalancing,
    ReserveAllocation,
    RoutingOptimization,
    CapitalEfficiency,
    ConcentrationReduction,
    ContagionMitigation,
    EmergencyLiquidity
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

public enum ReportType
{
    DailyLiquidity,
    StabilityReport,
    TreasuryEfficiency,
    RailPerformance,
    SystemicRisk,
    ComplianceReport,
    AdHoc
}
