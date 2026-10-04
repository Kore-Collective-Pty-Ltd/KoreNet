using KoreNet.Approvals.Core.Enums;

namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Configuration for the Event Hub ingestor that consumes Microsoft Graph change
/// notifications from the <c>graph-change-notifications</c> hub and turns them into
/// approval requests on the <c>korenet-approvals</c> topic.
/// Bound from the "ApprovalsEventHub" configuration section.
/// </summary>
public sealed class EventHubIngestorOptions
{
    public const string SectionName = "ApprovalsEventHub";

    /// <summary>
    /// Event Hubs connection string. Sourced from Key Vault secret
    /// <c>KORENET-APPROVALS-EH-CONNECTION</c> (env <c>APPROVALS_EVENTHUB_CONNECTION_STRING</c>).
    /// When null/empty the ingestor stays dormant.
    /// </summary>
    public string? ConnectionString { get; set; }

    /// <summary>Event hub name.</summary>
    public string EventHubName { get; set; } = "graph-change-notifications";

    /// <summary>Consumer group to read from.</summary>
    public string ConsumerGroup { get; set; } = "approval-processor";

    /// <summary>
    /// Azure Blob Storage connection string for the checkpoint store. Sourced from
    /// the deployment's <c>storage-connection-string</c> secret
    /// (env <c>AZURE_BLOB_CONNECTION_STRING</c> / <c>Azure__Storage__ConnectionString</c>).
    /// When null/empty the ingestor stays dormant (checkpointing is mandatory for
    /// resumable, load-balanced consumption — running without it would silently
    /// re-process or drop notifications).
    /// </summary>
    public string? BlobConnectionString { get; set; }

    /// <summary>Blob container that holds ownership + checkpoint state.</summary>
    public string BlobContainerName { get; set; } = "approvals-eventhub-checkpoints";

    /// <summary>
    /// Expected Graph <c>clientState</c> secret. When set, every notification must
    /// present a matching value or it is dropped (fail-closed). Sourced from
    /// <c>GRAPH_WEBHOOK_CLIENT_STATE</c> when not set explicitly.
    /// </summary>
    public string? ClientState { get; set; }

    /// <summary>Service Bus topic that approval-request envelopes are published to.</summary>
    public string TargetTopic { get; set; } = "korenet-approvals";

    /// <summary>Graph changeTypes that trigger an approval request. Others are ignored.</summary>
    public List<string> IncludedChangeTypes { get; set; } = ["created", "updated"];

    /// <summary>Default subject type when no resource-prefix rule matches.</summary>
    public ApprovalSubjectType DefaultSubjectType { get; set; } = ApprovalSubjectType.EscalationAction;

    /// <summary>
    /// Ordered resource-prefix → subject-type rules. The first prefix that the Graph
    /// <c>resource</c> starts with (case-insensitive) wins; otherwise
    /// <see cref="DefaultSubjectType"/> is used.
    /// </summary>
    public Dictionary<string, ApprovalSubjectType> ResourceSubjectTypeMap { get; set; } = new(StringComparer.OrdinalIgnoreCase);

    /// <summary>Prefix applied to the derived policy key.</summary>
    public string PolicyKeyPrefix { get; set; } = "msgraph";

    /// <summary>Number of events buffered before a checkpoint is written.</summary>
    public int CheckpointBatchSize { get; set; } = 20;

    /// <summary>
    /// How long a processor holds partition ownership before it must renew.
    /// Must comfortably exceed the slowest observed load-balancing cycle —
    /// observed ~103s cycles against the default ~90s ownership interval caused
    /// repeated ownership churn warnings. Default 5 minutes.
    /// </summary>
    public TimeSpan PartitionOwnershipExpiration { get; set; } = TimeSpan.FromMinutes(5);

    /// <summary>Cadence of the load-balancing cycle. Default 30 seconds.</summary>
    public TimeSpan LoadBalancingUpdateInterval { get; set; } = TimeSpan.FromSeconds(30);
}
