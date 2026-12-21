namespace InspectorGadget.Module.Models;

public class SystemMonitoringResult
{
    public bool Success { get; set; }
    public string MonitoringId { get; set; } = string.Empty;
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
    public SystemHealthSummary HealthSummary { get; set; } = new();
    public APOPipelineStatus APOPipeline { get; set; } = new();
    public List<ServiceHealthStatus> Services { get; set; } = new();
    public LICKMonitoringStatus LICKStatus { get; set; } = new();
    public LedgerMonitoringStatus LedgerStatus { get; set; } = new();
    public UETRMonitoringStatus UETRStatus { get; set; } = new();
}

public class SystemHealthSummary
{
    public string OverallStatus { get; set; } = string.Empty;
    public int TotalServices { get; set; }
    public int HealthyServices { get; set; }
    public int DegradedServices { get; set; }
    public int DownServices { get; set; }
    public double UptimePercentage { get; set; }
    public DateTime LastFullScanAt { get; set; } = DateTime.UtcNow;
}

public class APOPipelineStatus
{
    public int VisibleCount { get; set; }
    public int DependableCount { get; set; }
    public int AvailableCount { get; set; }
    public int SpendableCount { get; set; }
    public int TotalInPipeline { get; set; }
    public double AverageTransitionTimeMs { get; set; }
    public bool PipelineHealthy { get; set; }
    public List<APOTransitionMetric> RecentTransitions { get; set; } = new();
}

public class APOTransitionMetric
{
    public string TransactionId { get; set; } = string.Empty;
    public string FromState { get; set; } = string.Empty;
    public string ToState { get; set; } = string.Empty;
    public double DurationMs { get; set; }
    public DateTime TransitionTime { get; set; }
}

public class ServiceHealthStatus
{
    public string ServiceName { get; set; } = string.Empty;
    public string Endpoint { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public double ResponseTimeMs { get; set; }
    public DateTime LastChecked { get; set; } = DateTime.UtcNow;
    public bool Healthy { get; set; }
    public string Version { get; set; } = string.Empty;
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class LICKMonitoringStatus
{
    public bool Authenticated { get; set; }
    public string ActiveVariant { get; set; } = string.Empty;
    public LICKVariantStatus StandardLick { get; set; } = new();
    public LICKVariantStatus UVLick { get; set; } = new();
    public LICKVariantStatus OmniViewLick { get; set; } = new();
    public LICKVariantStatus OmegaCelestialLick { get; set; } = new();
    public LICKVariantStatus SovereignLick { get; set; } = new();
    public LICKVariantStatus LiquidityLick { get; set; } = new();
    public LICKVariantStatus SettlementLick { get; set; } = new();
}

public class LICKVariantStatus
{
    public bool Enabled { get; set; }
    public string Status { get; set; } = string.Empty;
    public DateTime LastVerified { get; set; } = DateTime.UtcNow;
    public int RequestsProcessed { get; set; }
}

public class LedgerMonitoringStatus
{
    public int PostedCount { get; set; }
    public int SettledCount { get; set; }
    public int SyncedCount { get; set; }
    public int AnchoredCount { get; set; }
    public int VerifiedCount { get; set; }
    public int ComplianceBlockedCount { get; set; }
    public int SchemaRejectCount { get; set; }
    public int BeneficiaryUnmappedCount { get; set; }
    public bool LedgerHealthy { get; set; }
}

public class UETRMonitoringStatus
{
    public int ActiveUETRs { get; set; }
    public int PendingApprovals { get; set; }
    public int CompletedToday { get; set; }
    public bool HubNodeConnected { get; set; }
    public string HubNodeStatus { get; set; } = string.Empty;
    public int IncomingCreditsVisible { get; set; }
    public int OutgoingDebitsVisible { get; set; }
}

public class MonitoringQueryRequest
{
    public string[] ServiceFilter { get; set; } = Array.Empty<string>();
    public bool IncludeAPO { get; set; } = true;
    public bool IncludeLICK { get; set; } = true;
    public bool IncludeLedger { get; set; } = true;
    public bool IncludeUETR { get; set; } = true;
    public int MetricsWindowMinutes { get; set; } = 60;
}
