namespace KoreNet.Correspondent.Domain.Models;

public sealed class CorridorScoreResult
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid CorridorId { get; set; }
    public double SlaComponent { get; set; }
    public double RejectionComponent { get; set; }
    public double LatencyComponent { get; set; }
    public double RegulatoryComponent { get; set; }
    public double TotalScore { get; set; }
    public double LatencyMs { get; set; }
    public DateTimeOffset ScoredUtc { get; set; } = DateTimeOffset.UtcNow;
}
