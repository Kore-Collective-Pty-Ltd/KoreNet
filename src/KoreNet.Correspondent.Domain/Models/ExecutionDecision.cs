namespace KoreNet.Correspondent.Domain.Models;

public sealed class ExecutionDecision
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public Guid ExecutionRequestId { get; set; }
    public bool Approved { get; set; }
    public string Reason { get; set; } = string.Empty;
    public double CorridorScore { get; set; }
    public double ConnectorScore { get; set; }
    public double RollingSla { get; set; }
    public string VisibilityState { get; set; } = string.Empty;
    public DateTimeOffset DecidedUtc { get; set; } = DateTimeOffset.UtcNow;
}
