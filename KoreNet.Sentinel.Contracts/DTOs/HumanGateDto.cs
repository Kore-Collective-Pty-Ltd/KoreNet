using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Human gate acknowledgment details.
/// </summary>
public sealed class HumanGateAckDto
{
    [JsonPropertyName("present")]
    public bool Present { get; set; }

    [JsonPropertyName("actor")]
    public string? Actor { get; set; }

    [JsonPropertyName("action")]
    public string? Action { get; set; }

    [JsonPropertyName("ack_timestamp_utc")]
    public DateTimeOffset? AckTimestampUtc { get; set; }
}

/// <summary>
/// Human gate configuration for Bryan-only authorization.
/// Mode is always SINGLE_STEP, no delegation allowed.
/// </summary>
public sealed class HumanGateDto
{
    [JsonPropertyName("required")]
    public bool Required { get; set; }

    [JsonPropertyName("mode")]
    public string Mode { get; set; } = "SINGLE_STEP";

    [JsonPropertyName("allowed_actors")]
    public List<string> AllowedActors { get; set; } = new();

    [JsonPropertyName("ack")]
    public HumanGateAckDto Ack { get; set; } = new();
}
