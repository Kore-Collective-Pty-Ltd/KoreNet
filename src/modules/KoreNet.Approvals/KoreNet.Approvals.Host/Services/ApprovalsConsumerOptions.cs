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
}
