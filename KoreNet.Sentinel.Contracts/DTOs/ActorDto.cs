using System.Text.Json.Serialization;
using KoreNet.Sentinel.Contracts.Enums;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Represents an actor performing an action in the Sentinel workflow.
/// </summary>
public sealed class ActorDto
{
    [JsonPropertyName("type")]
    public ActorType Type { get; set; }

    [JsonPropertyName("email")]
    public string? Email { get; set; }
}
