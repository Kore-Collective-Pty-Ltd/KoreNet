using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Error response DTO for validation and other errors.
/// </summary>
public sealed class ErrorResponseDto
{
    [JsonPropertyName("error")]
    public string Error { get; set; } = string.Empty;

    [JsonPropertyName("details")]
    public List<string>? Details { get; set; }
}
