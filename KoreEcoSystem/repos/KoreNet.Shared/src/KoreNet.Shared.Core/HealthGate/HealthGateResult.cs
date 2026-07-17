namespace KoreNet.Shared.Core.HealthGate;

public sealed record HealthGateResult
{
    public required bool Passed { get; init; }
    public required IReadOnlyList<HealthGateCheckResult> CheckResults { get; init; }
    public DateTimeOffset CheckedAt { get; init; } = DateTimeOffset.UtcNow;

    public IEnumerable<HealthGateCheckResult> FailedChecks =>
        CheckResults.Where(r => !r.IsReachable);
}
