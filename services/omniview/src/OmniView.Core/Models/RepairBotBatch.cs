namespace OmniView.Core.Models;

/// <summary>
/// Represents a batch of repair actions detected by the RepairBot.
/// Contains severity summary and counts for monitoring and alerting.
/// </summary>
public sealed class RepairBotBatch
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
    public List<VisibilityRepairAction> Actions { get; set; } = new();
    public SeveritySummary SeveritySummary { get; set; } = new();
    public RepairBotCounts Counts { get; set; } = new();
}

/// <summary>
/// Summary of actions grouped by severity level.
/// </summary>
public sealed class SeveritySummary
{
    public int Critical { get; set; }
    public int Warn { get; set; }
    public int Info { get; set; }

    public string HighestSeverity =>
        Critical > 0 ? "critical" :
        Warn > 0 ? "warn" : "info";
}

/// <summary>
/// Counts of repair actions and related metrics.
/// </summary>
public sealed class RepairBotCounts
{
    public int TotalActions { get; set; }
    public int UniqueRecords { get; set; }
    public int ReconcileActions { get; set; }
    public int AnchorActions { get; set; }
}
