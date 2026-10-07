using ALIE.Module.Models;

namespace ALIE.Module.Data;

/// <summary>
/// EF Core persistence entities for the ALIE module. Each entity carries indexed
/// scalar columns for query/filtering plus a <c>Document</c> column holding the
/// full JSON-serialized domain record, so the rich nested model (dictionaries,
/// nested lists, <c>Dictionary&lt;string,object&gt;</c> context) round-trips
/// faithfully without fragile owned-type mapping.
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

public sealed class ReportSubscriptionEntity
{
    public string SubscriptionId { get; set; } = string.Empty;
    public string SubscriberId { get; set; } = string.Empty;
    public bool IsActive { get; set; }
    public DateTime CreatedAt { get; set; }
    public string Document { get; set; } = string.Empty;
}
