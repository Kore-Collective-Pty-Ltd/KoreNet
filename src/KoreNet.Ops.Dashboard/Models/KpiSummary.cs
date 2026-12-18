namespace KoreNet.Ops.Dashboard.Models;

public sealed class KpiSummary
{
    public required DateTimeOffset Timestamp { get; init; }
    public required int ActiveQueues { get; init; }
    public required int HealthyQueues { get; init; }
    public required int UnhealthyQueues { get; init; }
    public required long TotalMessageCount { get; init; }
}
