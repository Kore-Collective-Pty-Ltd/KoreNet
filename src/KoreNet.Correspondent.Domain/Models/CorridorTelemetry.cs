namespace KoreNet.Correspondent.Domain.Models;

public sealed class CorridorTelemetry
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CorridorId { get; set; }
    public double SlaPerformance { get; set; }
    public double RejectionRate { get; set; }
    public double LatencyMs { get; set; }
    public double RegulatoryVolatility { get; set; }
    public DateTimeOffset RecordedUtc { get; set; } = DateTimeOffset.UtcNow;
}
