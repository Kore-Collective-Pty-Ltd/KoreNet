using System.Text.Json.Serialization;
using KoreNet.Sentinel.Contracts.Enums;

namespace KoreNet.Sentinel.Contracts.DTOs;

/// <summary>
/// Sentinel case response DTO with current state and evidence.
/// </summary>
public sealed class SentinelCaseDto
{
    [JsonPropertyName("kore_id")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("state")]
    public SentinelState State { get; set; }

    [JsonPropertyName("tier")]
    public int Tier { get; set; }

    [JsonPropertyName("tier_entered_at_utc")]
    public DateTimeOffset TierEnteredAtUtc { get; set; }

    [JsonPropertyName("sla_deadline_at_utc")]
    public DateTimeOffset SlaDeadlineAtUtc { get; set; }

    [JsonPropertyName("next_action")]
    public string NextAction { get; set; } = string.Empty;

    [JsonPropertyName("owner")]
    public string? Owner { get; set; }

    [JsonPropertyName("evidence_pack_uris")]
    public List<string> EvidencePackUris { get; set; } = new();

    [JsonPropertyName("audit_hash_manifest_uri")]
    public string? AuditHashManifestUri { get; set; }
}
