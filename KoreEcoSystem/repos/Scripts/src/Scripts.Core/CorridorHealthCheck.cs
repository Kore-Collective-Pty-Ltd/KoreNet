namespace Scripts.Core;

/// <summary>Operational script: check health of all corridors and report status.</summary>
public sealed class CorridorHealthCheck
{
    public HealthCheckReport Run(IReadOnlyList<CorridorHealthInput> corridors)
    {
        var healthy = corridors.Count(c => c.IsHealthy);
        var unhealthy = corridors.Where(c => !c.IsHealthy).ToList();
        return new HealthCheckReport
        {
            TotalCorridors = corridors.Count,
            HealthyCount = healthy,
            UnhealthyCount = unhealthy.Count,
            UnhealthyCorridors = unhealthy.Select(c => c.CorridorId).ToList(),
            OverallStatus = unhealthy.Count == 0 ? "AllHealthy" : unhealthy.Count * 2 > corridors.Count ? "Critical" : "Degraded",
            CheckedAt = DateTimeOffset.UtcNow
        };
    }
}

public sealed record CorridorHealthInput(string CorridorId, bool IsHealthy, decimal DriftScore, string LastStatus);

public sealed record HealthCheckReport
{
    public int TotalCorridors { get; init; }
    public int HealthyCount { get; init; }
    public int UnhealthyCount { get; init; }
    public required IReadOnlyList<string> UnhealthyCorridors { get; init; }
    public required string OverallStatus { get; init; }
    public DateTimeOffset CheckedAt { get; init; }
}
