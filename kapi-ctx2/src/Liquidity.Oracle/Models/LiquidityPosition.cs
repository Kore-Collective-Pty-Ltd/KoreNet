namespace KoreNet.Liquidity.Oracle.Models;

public sealed record LiquidityPosition
{
    public required string Net            { get; init; }
    public required string Asset          { get; init; }
    public required string Source         { get; init; }
    public decimal LedgerBalance          { get; init; }
    public decimal Reserved               { get; init; }
    public decimal SafetyBuffer           { get; init; }
    public decimal Available => LedgerBalance - Reserved - SafetyBuffer;
    public decimal MintCapacity           { get; init; }
    public decimal BridgeInventory        { get; init; }
    public long    StalenessMs            { get; init; }
    public string? SourceCursor           { get; init; }  // blockNumber or statementSeq
    public DateTimeOffset FetchedAt       { get; init; } = DateTimeOffset.UtcNow;
}

public sealed record LiquiditySnapshotResponse
{
    public required string  Version     { get; init; }
    public DateTimeOffset   GeneratedAt { get; init; } = DateTimeOffset.UtcNow;
    public required IReadOnlyList<LiquidityPosition> Positions { get; init; }
    public Dictionary<string, decimal> Available      { get; init; } = [];
    public Dictionary<string, string>  AvailableRails { get; init; } = [];
    public Dictionary<string, double>  HealthScores   { get; init; } = [];
}
