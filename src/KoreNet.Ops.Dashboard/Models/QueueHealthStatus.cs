namespace KoreNet.Ops.Dashboard.Models;

public sealed class QueueHealthStatus
{
    public required string QueueName { get; init; }
    public required long ActiveMessageCount { get; init; }
    public required long DeadLetterMessageCount { get; init; }
    public required bool IsHealthy { get; init; }
    public required DateTimeOffset CheckedAt { get; init; }
}
