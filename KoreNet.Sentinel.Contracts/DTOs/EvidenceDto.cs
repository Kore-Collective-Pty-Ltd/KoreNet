using System.Text.Json.Serialization;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Attachment with SHA256 hash for audit trail.
/// </summary>
public sealed class AttachmentDto
{
    [JsonPropertyName("name")]
    public string Name { get; set; } = string.Empty;

    [JsonPropertyName("uri")]
    public string Uri { get; set; } = string.Empty;

    [JsonPropertyName("sha256")]
    public string Sha256 { get; set; } = string.Empty;
}

/// <summary>
/// Evidence required for escalation actions.
/// absence_of_ack_proof is mandatory for tier transitions.
/// </summary>
public sealed class EvidenceDto
{
    [JsonPropertyName("absence_of_ack_proof")]
    public string AbsenceOfAckProof { get; set; } = string.Empty;

    [JsonPropertyName("uv_event_chain")]
    public string? UvEventChain { get; set; }

    [JsonPropertyName("lick_signature_hash")]
    public string? LickSignatureHash { get; set; }

    [JsonPropertyName("attachments")]
    public List<AttachmentDto> Attachments { get; set; } = new();
}
