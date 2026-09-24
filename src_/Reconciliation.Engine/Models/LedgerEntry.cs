namespace KoreNet.Reconciliation.Engine.Models;

public enum LedgerEntryType
{
    BankStatement,
    ChainEvent,
    BridgeEvent,
    MintLog,
    BurnLog,
    FeeCharge,
    ManualAdjustment
}

public enum MatchStatus { Unmatched, Matched, Exception }

public sealed record LedgerEntry
{
    public required string Id             { get; init; }
    public required LedgerEntryType Type  { get; init; }
    public required string Asset          { get; init; }
    public required string Net            { get; init; }
    public required decimal Amount        { get; init; }
    public string? ExternalRef            { get; init; }
    public string? TxIntentId             { get; init; }
    public string? RouteDecisionId        { get; init; }
    public string? SettlementId           { get; init; }
    public string? CorrelationId          { get; init; }
    public MatchStatus MatchStatus        { get; set; } = MatchStatus.Unmatched;
    public string? MatchedToId            { get; set; }
    public DateTimeOffset EntryTimestamp  { get; init; }
    public DateTimeOffset IngestedAt      { get; init; } = DateTimeOffset.UtcNow;
}

public sealed record ReconciliationException
{
    public required string Id              { get; init; }
    public required string ExceptionType   { get; init; }
    public required string Description     { get; init; }
    public string? EntryId                 { get; init; }
    public string? CounterEntryId          { get; init; }
    public decimal? Discrepancy            { get; init; }
    public string? CorrelationId           { get; init; }
    public bool Resolved                   { get; set; }
    public DateTimeOffset DetectedAt       { get; init; } = DateTimeOffset.UtcNow;
}

// -------- Ingest DTOs --------

public sealed record IngestLedgerEntryRequest
{
    public required LedgerEntryType Type  { get; init; }
    public required string Asset          { get; init; }
    public required string Net            { get; init; }
    public required decimal Amount        { get; init; }
    public string? ExternalRef            { get; init; }
    public string? TxIntentId             { get; init; }
    public string? RouteDecisionId        { get; init; }
    public string? SettlementId           { get; init; }
    public string? CorrelationId          { get; init; }
    public DateTimeOffset EntryTimestamp  { get; init; }
}
