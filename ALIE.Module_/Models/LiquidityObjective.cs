namespace ALIE.Module.Models;

/// <summary>
/// Sovereign liquidity objective registered via the v1 objectives API
/// (<c>POST /api/v1/objectives</c>). The full payload is persisted verbatim in
/// <see cref="Fabric.Data.Data.Models.LiquidityObjectiveEntity.Document"/>; the scalar fields are
/// the indexed projection used for listing and health reporting.
/// </summary>
public sealed record LiquidityObjective
{
    public string SchemaVersion { get; init; } = "1.0.0";
    public string ObjectiveId { get; init; } = string.Empty;
    public string Entity { get; init; } = string.Empty;
    public string Currency { get; init; } = string.Empty;
    public bool IsActive { get; init; }
    public DateTime RegisteredAt { get; init; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; init; } = DateTime.UtcNow;
}
