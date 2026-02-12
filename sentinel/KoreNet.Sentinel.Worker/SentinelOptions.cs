namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Configuration options for the Sentinel worker service.
/// </summary>
public class SentinelOptions
{
    /// <summary>
    /// Interval in seconds for the SLA timer loop.
    /// </summary>
    public int SlaTimerIntervalSeconds { get; set; } = 60;

    /// <summary>
    /// Interval in seconds for the outbox dispatcher loop.
    /// </summary>
    public int OutboxDispatcherIntervalSeconds { get; set; } = 30;

    /// <summary>
    /// Maximum number of events to process per batch.
    /// </summary>
    public int MaxEventsPerBatch { get; set; } = 100;

    /// <summary>
    /// Maximum retry attempts for failed operations.
    /// </summary>
    public int MaxRetryAttempts { get; set; } = 3;

    /// <summary>
    /// Delay in milliseconds between retry attempts.
    /// </summary>
    public int RetryDelayMs { get; set; } = 1000;

    /// <summary>
    /// Enable or disable the SLA timer worker.
    /// </summary>
    public bool EnableSlaTimer { get; set; } = true;

    /// <summary>
    /// Enable or disable the outbox dispatcher worker.
    /// </summary>
    public bool EnableOutboxDispatcher { get; set; } = true;

    /// <summary>
    /// Instance identifier for this Sentinel worker.
    /// </summary>
    public string InstanceId { get; set; } = Environment.MachineName;
}

/// <summary>
/// Configuration options for Azure Service Bus.
/// </summary>
public class ServiceBusOptions
{
    /// <summary>
    /// Azure Service Bus connection string.
    /// </summary>
    public string ConnectionString { get; set; } = string.Empty;

    /// <summary>
    /// Topic name for Sentinel events.
    /// </summary>
    public string TopicName { get; set; } = "sentinel-events";

    /// <summary>
    /// Subscription name for this Sentinel instance.
    /// </summary>
    public string SubscriptionName { get; set; } = "sentinel-worker";

    /// <summary>
    /// Maximum concurrent calls for message processing.
    /// </summary>
    public int MaxConcurrentCalls { get; set; } = 10;

    /// <summary>
    /// Prefetch count for message retrieval.
    /// </summary>
    public int PrefetchCount { get; set; } = 20;

    /// <summary>
    /// Lock duration in seconds for messages.
    /// </summary>
    public int LockDurationSeconds { get; set; } = 300;
}

/// <summary>
/// Configuration options for Fabric.Data gRPC client.
/// </summary>
public class FabricGrpcOptions
{
    /// <summary>
    /// gRPC endpoint for Fabric.Data service.
    /// </summary>
    public string Endpoint { get; set; } = "http://fabric-grpc.korenet-prod.svc.cluster.local:50051";

    /// <summary>
    /// Timeout in seconds for gRPC calls.
    /// </summary>
    public int TimeoutSeconds { get; set; } = 30;

    /// <summary>
    /// Enable or disable TLS for gRPC connections.
    /// </summary>
    public bool UseTls { get; set; } = false;
}
