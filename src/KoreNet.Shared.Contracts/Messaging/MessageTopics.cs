using System.Security.Cryptography;

namespace KoreNet.Shared.Contracts.Messaging;

/// <summary>
/// Standard message topics for KoreNet service bus communication.
/// All services must use these topic names for consistent eventing.
/// </summary>
public static class MessageTopics
{
    /// <summary>
    /// Topic for ledger events (postings, balance updates, account operations).
    /// </summary>
    public const string LedgerEvents = "ledger-events";

    /// <summary>
    /// Topic for sentinel alerts (threshold breaches, anomalies, compliance violations).
    /// </summary>
    public const string SentinelAlerts = "sentinel-alerts";

    /// <summary>
    /// Topic for artifact generation events (PDFs, CSVs, evidence bundles).
    /// </summary>
    public const string ArtifactGenerated = "artifact-generated";

    /// <summary>
    /// Topic for forensic events (evidence collection, investigations).
    /// </summary>
    public const string ForensicEvents = "forensic-events";

    /// <summary>
    /// Topic for activation events (vault, account, KoreID state changes).
    /// </summary>
    public const string ActivationEvents = "activation-events";

    /// <summary>
    /// Topic for genesis events (epoch sealing, anchor creation).
    /// </summary>
    public const string GenesisEvents = "genesis-events";

    /// <summary>
    /// Topic for settlement events (SWIFT, RTGS, ACH settlements).
    /// </summary>
    public const string SettlementEvents = "settlement-events";

    /// <summary>
    /// Topic for compliance events (AML, KYC, sanctions screening).
    /// </summary>
    public const string ComplianceEvents = "compliance-events";

    /// <summary>
    /// Gets all standard topic names.
    /// </summary>
    public static IReadOnlyList<string> AllTopics => new[]
    {
        LedgerEvents,
        SentinelAlerts,
        ArtifactGenerated,
        ForensicEvents,
        ActivationEvents,
        GenesisEvents,
        SettlementEvents,
        ComplianceEvents
    };
}

/// <summary>
/// Standard message envelope for all KoreNet messages.
/// Ensures consistent structure across all topics.
/// </summary>
public class MessageEnvelope<T> where T : class
{
    /// <summary>
    /// Unique message ID.
    /// </summary>
    public string MessageId { get; set; } = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..40];

    /// <summary>
    /// Message type discriminator.
    /// </summary>
    public string MessageType { get; set; } = typeof(T).Name;

    /// <summary>
    /// Correlation ID for distributed tracing.
    /// </summary>
    public string CorrelationId { get; set; } = string.Empty;

    /// <summary>
    /// Epoch ID when relevant.
    /// </summary>
    public string? EpochId { get; set; }

    /// <summary>
    /// Bank profile when relevant.
    /// </summary>
    public string? BankProfile { get; set; }

    /// <summary>
    /// Source service that published the message.
    /// </summary>
    public string SourceService { get; set; } = string.Empty;

    /// <summary>
    /// Message payload.
    /// </summary>
    public T Payload { get; set; } = null!;

    /// <summary>
    /// Message timestamp.
    /// </summary>
    public DateTime PublishedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Retry count for poison message handling.
    /// </summary>
    public int RetryCount { get; set; }

    /// <summary>
    /// Maximum retry attempts before dead-lettering.
    /// </summary>
    public int MaxRetries { get; set; } = 5;

    /// <summary>
    /// Additional metadata.
    /// </summary>
    public Dictionary<string, string> Metadata { get; set; } = new();
}

/// <summary>
/// Configuration for message retry and backoff.
/// </summary>
public class RetryConfiguration
{
    /// <summary>
    /// Maximum number of retry attempts.
    /// </summary>
    public int MaxRetries { get; set; } = 5;

    /// <summary>
    /// Initial backoff delay in milliseconds.
    /// </summary>
    public int InitialBackoffMs { get; set; } = 1000;

    /// <summary>
    /// Maximum backoff delay in milliseconds.
    /// </summary>
    public int MaxBackoffMs { get; set; } = 60000;

    /// <summary>
    /// Backoff multiplier for exponential backoff.
    /// </summary>
    public double BackoffMultiplier { get; set; } = 2.0;

    /// <summary>
    /// Whether to add jitter to backoff delays.
    /// </summary>
    public bool UseJitter { get; set; } = true;

    /// <summary>
    /// Calculates the backoff delay for a given retry attempt.
    /// </summary>
    public int CalculateBackoff(int retryAttempt)
    {
        var delay = (int)(InitialBackoffMs * Math.Pow(BackoffMultiplier, retryAttempt));
        delay = Math.Min(delay, MaxBackoffMs);

        if (UseJitter)
        {
            var jitter = new Random().Next(0, delay / 4);
            delay += jitter;
        }

        return delay;
    }
}
