namespace KoreNet.Settlement.StateMachine.Models;

public enum SettlementState
{
    Created,
    Routed,
    Reserved,
    Executing,
    AwaitingFinality,
    Settled,
    Failed
}

public sealed record SettlementRecord
{
    public required string Id             { get; init; }
    public required string TxIntentId     { get; init; }
    public required string RouteDecisionId{ get; init; }
    public string? ReservationId          { get; set; }
    public SettlementState State          { get; set; } = SettlementState.Created;
    public string? FailureCode            { get; set; }
    public string? FailureMessage         { get; set; }
    public string? CorrelationId          { get; init; }
    public DateTimeOffset CreatedAt       { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset UpdatedAt       { get; set; } = DateTimeOffset.UtcNow;
    public List<StateTransition> Transitions { get; init; } = [];
}

public sealed record StateTransition
{
    public SettlementState From        { get; init; }
    public SettlementState To          { get; init; }
    public string? Reason              { get; init; }
    public DateTimeOffset OccurredAt   { get; init; } = DateTimeOffset.UtcNow;
}
