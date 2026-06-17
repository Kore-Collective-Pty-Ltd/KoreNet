namespace KoreNet.Correspondent.Domain.Models;

public sealed class CorridorTelemetryRollup
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CorridorId { get; set; }
    public double AvgSlaPerformance { get; set; }
    public double AvgRejectionRate { get; set; }
    public double AvgLatencyMs { get; set; }
    public double AvgRegulatoryVolatility { get; set; }
    public int SampleCount { get; set; }
    public int RollingWindowHours { get; set; }
    public DateTimeOffset WindowStart { get; set; }
    public DateTimeOffset WindowEnd { get; set; }
    public DateTimeOffset RolledUtc { get; set; } = DateTimeOffset.UtcNow;
}
