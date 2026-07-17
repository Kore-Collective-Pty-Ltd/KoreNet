namespace KoreNet.Correspondent.Domain.Models;

using KoreNet.Correspondent.Domain.Enums;

public sealed class ConnectorExecutionState
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string ConnectorId { get; set; } = string.Empty;
    public bool ExecutionEnabled { get; set; }
    public VisibilityState CurrentVisibility { get; set; }
    public double CorridorScore { get; set; }
    public double ConnectorScore { get; set; }
    public double RollingSla { get; set; }
    public bool AmlPassing { get; set; }
    public bool SanctionsPassing { get; set; }
    public bool RegulatoryLock { get; set; }
    public string DenialReason { get; set; } = string.Empty;
    public DateTimeOffset UpdatedUtc { get; set; } = DateTimeOffset.UtcNow;
}
