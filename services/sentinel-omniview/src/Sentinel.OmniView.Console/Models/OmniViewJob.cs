namespace Sentinel.OmniView.Console.Models;

public sealed class OmniViewJob
{
    // PRODUCTION: ID generation requires real KoreID service integration
    _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
    throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
    public string KrptId { get; set; } = string.Empty;
    public OmniViewJobMode Mode { get; set; } = OmniViewJobMode.STANDARD;
    public OmniViewJobStatus Status { get; set; } = OmniViewJobStatus.Pending;
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime? StartedAt { get; set; }
    public DateTime? CompletedAt { get; set; }
    public string? TriggeredBy { get; set; }
    public string? TriggeredByRole { get; set; }
    public OmniViewJobParameters Parameters { get; set; } = new();
    public OmniViewJobSummary? Summary { get; set; }
    public string? ErrorMessage { get; set; }
}

public enum OmniViewJobMode
{
    STANDARD,
    GOD_MODE
}

public enum OmniViewJobStatus
{
    Pending,
    Running,
    Completed,
    Failed,
    Cancelled
}

public sealed class OmniViewJobParameters
{
    public DateTime DateFrom { get; set; } = DateTime.UtcNow.AddDays(-1);
    public DateTime DateTo { get; set; } = DateTime.UtcNow;
    public List<string> AccountFilter { get; set; } = new();
    public bool DryRun { get; set; } = true;
    public bool EnforceVisibility { get; set; } = false;
    public string Profile { get; set; } = "default";
    public string LickLevel { get; set; } = "standard";
    public bool AnchorToBlockchain { get; set; } = false;
    public bool BroadcastToUll { get; set; } = true;
    public bool GenerateReports { get; set; } = true;
    public List<string> ReportFormats { get; set; } = new() { "PDF", "JSON" };
}

public sealed class OmniViewJobSummary
{
    public int TransactionsIngested { get; set; }
    public int TransactionsMerged { get; set; }
    public int DuplicatesRemoved { get; set; }
    public int ConflictsResolved { get; set; }
    public int VisibilityEnforcements { get; set; }
    public int AnchorsCreated { get; set; }
    public int UvBroadcasts { get; set; }
    public int ReportsGenerated { get; set; }
    public decimal TotalInboundAmount { get; set; }
    public decimal TotalOutboundAmount { get; set; }
    public int UniqueAccounts { get; set; }
    public int DataSourcesUsed { get; set; }
    public TimeSpan Duration { get; set; }
}
