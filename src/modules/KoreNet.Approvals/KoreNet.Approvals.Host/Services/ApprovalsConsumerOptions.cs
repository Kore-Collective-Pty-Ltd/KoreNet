namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Configuration for the Service Bus approval consumer that drains the canonical
/// <c>korenet-graph-events</c> topic using a dedicated durable subscription.
/// Bound from the "ApprovalsConsumer" configuration section.
/// </summary>
public sealed class ApprovalsConsumerOptions
{
    public const string SectionName = "ApprovalsConsumer";

    /// <summary>
    /// Service Bus connection string. Sourced from Key Vault secret
    /// <c>KORENET-APPROVALS-SB-CONNECTION</c> (env <c>APPROVALS_SERVICEBUS_CONNECTION_STRING</c>).
    /// When null/empty readiness fails and the consumer does not start.
    /// </summary>
    public string? ConnectionString { get; set; }

    /// <summary>Topic to subscribe to.</summary>
    public string TopicName { get; set; } = "korenet-graph-events";

    /// <summary>Subscription on the topic.</summary>
    public string SubscriptionName { get; set; } = "teams-approval-integration";

    /// <summary>Maximum messages processed concurrently.</summary>
    public int MaxConcurrentCalls { get; set; } = 4;

    /// <summary>Prefetch count for the processor.</summary>
    public int PrefetchCount { get; set; } = 0;

    /// <summary>
    /// When true, every inbound approval message MUST carry a valid LICK signature
    /// (<c>X-Kore-LICK-Signature</c> / <c>X-Kore-LICK-Timestamp</c>) or it is dead-lettered.
    /// This is required for the canonical Graph consumer. A missing or invalid signature
    /// is dead-lettered. Sourced from <c>ApprovalsConsumer:RequireLickSignature</c>.
    /// </summary>
    public bool RequireLickSignature { get; set; } = true;
}
