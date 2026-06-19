namespace GBCC.Core;

public sealed class GBCCService
{
    public GBCCDashboard GetDashboard() => new()
    {
        TransactionFlowStatus = "Operational",
        ActiveCorridors = 0,
        PendingApprovals = 0,
        QuorumStatus = "NoQuorumPending"
    };
}

public sealed record GBCCDashboard
{
    public required string TransactionFlowStatus { get; init; }
    public int ActiveCorridors { get; init; }
    public int PendingApprovals { get; init; }
    public required string QuorumStatus { get; init; }
}
