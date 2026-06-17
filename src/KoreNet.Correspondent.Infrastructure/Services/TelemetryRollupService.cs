namespace KoreNet.Correspondent.Infrastructure.Services;

using KoreNet.Correspondent.Domain.Models;

public static class TelemetryRollupService
{
    public static CorridorTelemetryRollup Aggregate(Guid corridorId, List<CorridorTelemetry> telemetries, int rollingWindowHours)
    {
        if (telemetries.Count == 0)
        {
            return new CorridorTelemetryRollup
            {
                CorridorId = corridorId,
                RollingWindowHours = rollingWindowHours,
                WindowStart = DateTimeOffset.UtcNow.AddHours(-rollingWindowHours),
                WindowEnd = DateTimeOffset.UtcNow
            };
        }

        return new CorridorTelemetryRollup
        {
            CorridorId = corridorId,
            AvgSlaPerformance = telemetries.Average(t => t.SlaPerformance),
            AvgRejectionRate = telemetries.Average(t => t.RejectionRate),
            AvgLatencyMs = telemetries.Average(t => t.LatencyMs),
            AvgRegulatoryVolatility = telemetries.Average(t => t.RegulatoryVolatility),
            SampleCount = telemetries.Count,
            RollingWindowHours = rollingWindowHours,
            WindowStart = telemetries.Min(t => t.RecordedUtc),
            WindowEnd = telemetries.Max(t => t.RecordedUtc)
        };
    }
}
