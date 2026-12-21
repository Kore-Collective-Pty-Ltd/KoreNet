namespace KoreNet.Settlement.RoutePlanner.Models;

/// <summary>
/// Intent submitted to the route planner.  Every field is required for deterministic routing.
/// </summary>
public sealed record TxIntent
{
    public required decimal Amount         { get; init; }
    public required string  Asset          { get; init; }
    public required string  SourceNet      { get; init; }
    public required string  DestNet        { get; init; }
    public required string  RiskTier       { get; init; }
    public required DateTimeOffset DeadlineUtc { get; init; }
    public required string  SettlementType { get; init; }
    public required string  ClientId       { get; init; }
    public required string  CorrelationId  { get; init; }

    /// <summary>Snapshot version of the liquidity/oracle state used for routing.</summary>
    public string? SnapshotVersion { get; init; }
}
