using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Event record for Sentinel case action execution.
/// </summary>
public sealed class EventDto
{
    [JsonPropertyName("event_id")]
    public string EventId { get; set; } = string.Empty;

    [JsonPropertyName("timestamp_utc")]
    public DateTimeOffset TimestampUtc { get; set; }

    [JsonPropertyName("tier")]
    public int? Tier { get; set; }

    [JsonPropertyName("action")]
    public string Action { get; set; } = string.Empty;

    [JsonPropertyName("outcome")]
    public string Outcome { get; set; } = string.Empty;

    [JsonPropertyName("artifact_uri")]
    public string? ArtifactUri { get; set; }

    [JsonPropertyName("hash")]
    public string? Hash { get; set; }
}
