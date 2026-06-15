namespace OmniView.Core.Services;

/// <summary>
/// Configuration options for the RepairBot background service.
/// </summary>
public sealed class RepairBotOptions
{
    public const string SectionName = "RepairBot";

    /// <summary>
    /// Whether the RepairBot is enabled. Default: false.
    /// </summary>
    public bool Enabled { get; set; } = false;

    /// <summary>
    /// Interval in seconds between repair plan checks. Default: 300 (5 minutes).
    /// </summary>
    public int IntervalSeconds { get; set; } = 300;

    /// <summary>
    /// Whether to automatically create repair jobs from batches. Default: true.
    /// </summary>
    public bool AutoCreateJobs { get; set; } = true;

    /// <summary>
    /// Whether to publish KRPT triggers for batches. Default: true.
    /// </summary>
    public bool PublishKrptTriggers { get; set; } = true;

    /// <summary>
    /// Minimum severity level to create jobs for. Default: "info".
    /// Options: "info", "warn", "critical"
    /// </summary>
    public string MinimumSeverityForJobs { get; set; } = "info";
}
