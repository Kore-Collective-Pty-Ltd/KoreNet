namespace KoreNet.Shared.Core.HealthGate;

public sealed record HealthGateCheckResult
{
    public required string DependencyName { get; init; }
    public required bool IsReachable { get; init; }
    public string? ErrorMessage { get; init; }
    public TimeSpan ResponseTime { get; init; }
    public DateTimeOffset CheckedAt { get; init; } = DateTimeOffset.UtcNow;
}
