namespace KoreNet.Messaging.Topics;

/// <summary>
/// Standard KoreNet Service Bus topics for cross-service communication.
/// All services publish/subscribe via these topics.
/// </summary>
public static class KoreNetTopics
{
    /// <summary>
    /// Topic for ledger events (postings, balance updates, reconciliation).
    /// Published by: KoreNet.Posting, KoreNet.Activation
    /// Subscribed by: KoreNet.Recognition, KoreNet.Sentinel, KoreNet.Forensics
    /// </summary>
    public const string LedgerEvents = "ledger-events";

    /// <summary>
    /// Topic for sentinel monitoring alerts.
    /// Published by: KoreNet.Sentinel
    /// Subscribed by: KoreNet.Forensics, KoreNet.API, Operations Dashboard
    /// </summary>
    public const string SentinelAlerts = "sentinel-alerts";

    /// <summary>
    /// Topic for artifact generation notifications.
    /// Published by: KoreNet.Recognition, KoreNet.Artifacts, KoreNet.Genesis
    /// Subscribed by: KoreNet.API, Storage Services, Notification Services
    /// </summary>
    public const string ArtifactGenerated = "artifact-generated";

    /// <summary>
    /// Topic for forensic evidence events (APPEND-ONLY).
    /// Published by: KoreNet.Forensics, KoreNet.Sentinel
    /// Subscribed by: Compliance Services, Audit Services, Legal Hold
    /// </summary>
    public const string ForensicEvents = "forensic-events";

    /// <summary>
    /// Topic for activation state changes.
    /// Published by: KoreNet.Activation
    /// Subscribed by: KoreNet.Posting, KoreNet.Sentinel, KoreNet.API
    /// </summary>
    public const string ActivationEvents = "activation-events";

    /// <summary>
    /// Topic for genesis anchor events.
    /// Published by: KoreNet.Genesis
    /// Subscribed by: KoreNet.Forensics, Audit Services
    /// </summary>
    public const string GenesisEvents = "genesis-events";

    /// <summary>
    /// All standard topics for service initialization.
    /// </summary>
    public static readonly string[] All = new[]
    {
        LedgerEvents,
        SentinelAlerts,
        ArtifactGenerated,
        ForensicEvents,
        ActivationEvents,
        GenesisEvents
    };
}

/// <summary>
/// Standard subscription names for KoreNet services.
/// </summary>
public static class KoreNetSubscriptions
{
    public const string SentinelWorker = "sentinel-worker";
    public const string ForensicsCollector = "forensics-collector";
    public const string RecognitionProcessor = "recognition-processor";
    public const string ArtifactProcessor = "artifact-processor";
    public const string ApiNotifier = "api-notifier";
    public const string AuditLogger = "audit-logger";
    public const string ComplianceMonitor = "compliance-monitor";
}
