using System.Text.Json.Serialization;
using KoreNet.Sentinel.Contracts.Enums;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Action to perform on a Sentinel case.
/// </summary>
public sealed class ActionDto
{
    [JsonPropertyName("type")]
    public TierActionType Type { get; set; }

    [JsonPropertyName("target_tier")]
    public int? TargetTier { get; set; }

    [JsonPropertyName("reason")]
    public string Reason { get; set; } = string.Empty;

    [JsonPropertyName("evidence")]
    public EvidenceDto? Evidence { get; set; }
}
