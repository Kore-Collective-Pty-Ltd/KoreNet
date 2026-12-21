using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Options for Sentinel case action execution.
/// </summary>
public sealed class OptionsDto
{
    [JsonPropertyName("dry_run")]
    public bool DryRun { get; set; } = false;

    [JsonPropertyName("generate_documents")]
    public bool GenerateDocuments { get; set; } = true;

    [JsonPropertyName("notify")]
    public bool Notify { get; set; } = true;
}
