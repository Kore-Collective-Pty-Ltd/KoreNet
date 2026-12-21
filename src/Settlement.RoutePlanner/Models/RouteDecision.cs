namespace KoreNet.Settlement.RoutePlanner.Models;

public sealed record RouteStep
{
    public required string Rail       { get; init; }
    public required string FromNet    { get; init; }
    public required string ToNet      { get; init; }
    public required string Provider   { get; init; }
    public decimal EstimatedCost      { get; init; }
    public TimeSpan EstimatedDuration { get; init; }
}

public sealed record RouteDecision
{
    public required string RouteId              { get; init; }
    public required TxIntent Intent             { get; init; }
    public required RouteStep[] Steps           { get; init; }
    public decimal TotalCost                    { get; init; }
    public DateTimeOffset ExpectedSettlementUtc { get; init; }
    public required string PolicyVersion        { get; init; }
    public required string[] ReasonTrace        { get; init; }
    public required string SnapshotVersion      { get; init; }
    public DateTimeOffset CreatedUtc            { get; init; } = DateTimeOffset.UtcNow;
}
