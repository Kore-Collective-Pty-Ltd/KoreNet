namespace KoreNet.Approvals.Host.Services;

/// <summary>
/// Configuration for the Service Bus approval consumer that drains the
/// <c>korenet-approvals</c> topic / <c>approval-service</c> subscription.
/// Bound from the "ApprovalsConsumer" configuration section.
/// </summary>
public sealed class ApprovalsConsumerOptions
{
    public const string SectionName = "ApprovalsConsumer";

    /// <summary>
    /// Service Bus connection string. Sourced from Key Vault secret
    /// <c>KORENET-APPROVALS-SB-CONNECTION</c> (env <c>APPROVALS_SERVICEBUS_CONNECTION_STRING</c>).
    /// When null/empty the consumer stays dormant and does not start.
    /// </summary>
    public string? ConnectionString { get; set; }

    /// <summary>Topic to subscribe to.</summary>
    public string TopicName { get; set; } = "korenet-approvals";

    /// <summary>Subscription on the topic.</summary>
    public string SubscriptionName { get; set; } = "approval-service";

    /// <summary>Maximum messages processed concurrently.</summary>
    public int MaxConcurrentCalls { get; set; } = 4;

    /// <summary>Prefetch count for the processor.</summary>
    public int PrefetchCount { get; set; } = 0;

    /// <summary>
    /// When true, every inbound approval message MUST carry a valid LICK signature
    /// (<c>X-Kore-LICK-Signature</c> / <c>X-Kore-LICK-Timestamp</c>) or it is dead-lettered.
    /// Defaults to false for progressive rollout: while false, a message with NO signature
    /// is logged but allowed (tolerating unsigned legacy publishers), whereas a message with
    /// a present-but-invalid signature is ALWAYS rejected. Set true once every approval
    /// publisher is confirmed signing. Sourced from <c>ApprovalsConsumer:RequireLickSignature</c>.
    /// </summary>
    public bool RequireLickSignature { get; set; } = false;
}
