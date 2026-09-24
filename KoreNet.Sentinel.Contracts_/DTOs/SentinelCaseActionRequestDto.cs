using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Request DTO for Sentinel case action endpoint.
/// POST /sentinel/escalation/v1/case/action
/// </summary>
public sealed class SentinelCaseActionRequestDto
{
    [JsonPropertyName("request_id")]
    public string RequestId { get; set; } = string.Empty;

    [JsonPropertyName("timestamp_utc")]
    public DateTimeOffset TimestampUtc { get; set; }

    [JsonPropertyName("actor")]
    public ActorDto Actor { get; set; } = new();

    [JsonPropertyName("human_gate")]
    public HumanGateDto HumanGate { get; set; } = new();

    [JsonPropertyName("case")]
    public CaseDto Case { get; set; } = new();

    [JsonPropertyName("action")]
    public ActionDto Action { get; set; } = new();

    [JsonPropertyName("options")]
    public OptionsDto? Options { get; set; }
}
