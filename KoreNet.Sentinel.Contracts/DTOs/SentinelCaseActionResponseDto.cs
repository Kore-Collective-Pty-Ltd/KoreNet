using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Response DTO for Sentinel case action endpoint.
/// </summary>
public sealed class SentinelCaseActionResponseDto
{
    [JsonPropertyName("ok")]
    public bool Ok { get; set; }

    [JsonPropertyName("case")]
    public SentinelCaseDto? Case { get; set; }

    [JsonPropertyName("events")]
    public List<EventDto> Events { get; set; } = new();

    [JsonPropertyName("errors")]
    public List<string> Errors { get; set; } = new();
}
