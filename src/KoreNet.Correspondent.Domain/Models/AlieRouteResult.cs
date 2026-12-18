namespace KoreNet.Correspondent.Domain.Models;

public sealed class AlieRouteResult
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid RequestId { get; set; }
    public Guid? SelectedCorridorId { get; set; }
    public double? CorridorScore { get; set; }
    public double? CorridorLatencyMs { get; set; }
    public bool Routed { get; set; }
    public string DenialReason { get; set; } = string.Empty;
    public DateTimeOffset ResolvedUtc { get; set; } = DateTimeOffset.UtcNow;
}
