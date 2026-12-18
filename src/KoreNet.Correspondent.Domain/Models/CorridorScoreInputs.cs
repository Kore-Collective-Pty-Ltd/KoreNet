namespace KoreNet.Correspondent.Domain.Models;

public sealed class CorridorScoreInputs
{
    public Guid CorridorId { get; set; }
    public double SlaPerformance { get; set; }
    public double RejectionRate { get; set; }
    public double LatencyMs { get; set; }
    public double RegulatoryVolatility { get; set; }
}
