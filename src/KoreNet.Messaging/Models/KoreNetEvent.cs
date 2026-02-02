using System.Text.Json.Serialization;
using System.Security.Cryptography;

namespace KoreNet.Messaging.Models;

public class KoreNetEvent
{
    [JsonPropertyName("eventId")]
    public string EventId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("eventType")]
    public string EventType { get; set; } = string.Empty;

    [JsonPropertyName("topic")]
    public string Topic { get; set; } = string.Empty;

    [JsonPropertyName("koreId")]
    public string? KoreId { get; set; }

    [JsonPropertyName("correlationId")]
    public string? CorrelationId { get; set; }

    [JsonPropertyName("timestamp")]
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("source")]
    public string Source { get; set; } = "KoreNet";

    [JsonPropertyName("version")]
    public string Version { get; set; } = "7.7.7";

    [JsonPropertyName("payload")]
    public object? Payload { get; set; }

    [JsonPropertyName("metadata")]
    public Dictionary<string, string> Metadata { get; set; } = new();
}

public class LedgerEvent : KoreNetEvent
{
    public LedgerEvent()
    {
        Topic = KoreNetTopics.LedgerEvents;
        EventType = "LedgerEvent";
    }

    [JsonPropertyName("ledgerType")]
    public string LedgerType { get; set; } = string.Empty;

    [JsonPropertyName("transactionId")]
    public string? TransactionId { get; set; }

    [JsonPropertyName("vaultId")]
    public string? VaultId { get; set; }

    [JsonPropertyName("amount")]
    public decimal? Amount { get; set; }

    [JsonPropertyName("currency")]
    public string? Currency { get; set; }

    [JsonPropertyName("state")]
    public string State { get; set; } = string.Empty;

    [JsonPropertyName("previousState")]
    public string? PreviousState { get; set; }
}

public class SentinelAlert : KoreNetEvent
{
    public SentinelAlert()
    {
        Topic = KoreNetTopics.SentinelAlerts;
        EventType = "SentinelAlert";
    }

    [JsonPropertyName("alertId")]
    public string AlertId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("severity")]
    public AlertSeverity Severity { get; set; } = AlertSeverity.Info;

    [JsonPropertyName("category")]
    public string Category { get; set; } = string.Empty;

    [JsonPropertyName("title")]
    public string Title { get; set; } = string.Empty;

    [JsonPropertyName("message")]
    public string Message { get; set; } = string.Empty;

    [JsonPropertyName("affectedResource")]
    public string? AffectedResource { get; set; }

    [JsonPropertyName("recommendedAction")]
    public string? RecommendedAction { get; set; }

    [JsonPropertyName("escalationLevel")]
    public int EscalationLevel { get; set; } = 0;
}

public class ArtifactGeneratedEvent : KoreNetEvent
{
    public ArtifactGeneratedEvent()
    {
        Topic = KoreNetTopics.ArtifactGenerated;
        EventType = "ArtifactGenerated";
    }

    [JsonPropertyName("artifactId")]
    public string ArtifactId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("artifactType")]
    public string ArtifactType { get; set; } = string.Empty;

    [JsonPropertyName("fileName")]
    public string? FileName { get; set; }

    [JsonPropertyName("contentType")]
    public string? ContentType { get; set; }

    [JsonPropertyName("storageLocation")]
    public string? StorageLocation { get; set; }

    [JsonPropertyName("hash")]
    public string? Hash { get; set; }

    [JsonPropertyName("size")]
    public long? Size { get; set; }
}

public class ForensicEvent : KoreNetEvent
{
    public ForensicEvent()
    {
        Topic = KoreNetTopics.ForensicEvents;
        EventType = "ForensicEvent";
    }

    [JsonPropertyName("forensicId")]
    public string ForensicId { get; set; } = new Guid(RandomNumberGenerator.GetBytes(16)).ToString();

    [JsonPropertyName("action")]
    public string Action { get; set; } = string.Empty;

    [JsonPropertyName("actor")]
    public string? Actor { get; set; }

    [JsonPropertyName("targetResource")]
    public string? TargetResource { get; set; }

    [JsonPropertyName("ipAddress")]
    public string? IpAddress { get; set; }

    [JsonPropertyName("userAgent")]
    public string? UserAgent { get; set; }

    [JsonPropertyName("outcome")]
    public string Outcome { get; set; } = "Success";

    [JsonPropertyName("details")]
    public Dictionary<string, object> Details { get; set; } = new();

    [JsonPropertyName("immutable")]
    public bool Immutable { get; set; } = true;
}

public enum AlertSeverity
{
    Info = 0,
    Warning = 1,
    Error = 2,
    Critical = 3,
    Emergency = 4
}

public static class KoreNetTopics
{
    public const string LedgerEvents = "ledger-events";
    public const string SentinelAlerts = "sentinel-alerts";
    public const string ArtifactGenerated = "artifact-generated";
    public const string ForensicEvents = "forensic-events";

    public static readonly string[] AllTopics = new[]
    {
        LedgerEvents,
        SentinelAlerts,
        ArtifactGenerated,
        ForensicEvents
    };
}
