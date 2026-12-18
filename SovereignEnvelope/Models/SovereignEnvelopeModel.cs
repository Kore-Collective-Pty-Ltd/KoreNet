using System.Text.Json.Serialization;

namespace SovereignEnvelope.Models;

/// <summary>
/// Canonical authorisation envelope required by all financially material actions.
/// Every regulated instruction entering KoreNet MUST carry a valid SovereignEnvelope.
/// Sentinel halts the platform if this envelope is missing or invalid.
/// </summary>
public sealed record SovereignEnvelopeModel
{
    /// <summary>Globally unique correlation ID for this instruction (UUID v4).</summary>
    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    /// <summary>UETR or equivalent ISO 20022 end-to-end reference.</summary>
    [JsonPropertyName("uetr_or_equivalent")]
    public required string UetrOrEquivalent { get; init; }

    /// <summary>Actor identity (KoreNet principal ID or Entra Object ID).</summary>
    [JsonPropertyName("actor")]
    public required string Actor { get; init; }

    /// <summary>Declared intent of the instruction (human-readable + machine-parseable).</summary>
    [JsonPropertyName("intent")]
    public required string Intent { get; init; }

    /// <summary>Policy references that authorise this instruction.</summary>
    [JsonPropertyName("policy_refs")]
    public IReadOnlyList<string> PolicyRefs { get; init; } = [];

    /// <summary>Evidence references (Sentinel proof IDs, OmniView snapshot IDs).</summary>
    [JsonPropertyName("evidence_refs")]
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];

    /// <summary>UV mode identifier (e.g. "UV_DUAL", "UV_SINGLE", "UV_OVERRIDE").</summary>
    [JsonPropertyName("uv_mode")]
    public string UvMode { get; init; } = "UV_STANDARD";

    /// <summary>LICK variant identifier used for signature verification.</summary>
    [JsonPropertyName("lick_variant")]
    public string LickVariant { get; init; } = "LICK_DEFAULT";

    /// <summary>Extension modifiers — config-driven, no magic constants.</summary>
    [JsonPropertyName("modifiers")]
    public IReadOnlyList<string> Modifiers { get; init; } = [];

    /// <summary>LICK cryptographic signatures over this envelope.</summary>
    [JsonPropertyName("signatures")]
    public IReadOnlyList<EnvelopeSignature> Signatures { get; init; } = [];

    /// <summary>UTC timestamp when this envelope was issued (ISO 8601).</summary>
    [JsonPropertyName("issued_at")]
    public DateTimeOffset IssuedAt { get; init; } = DateTimeOffset.UtcNow;

    /// <summary>Expiry for replay protection (default: 5 minutes from IssuedAt).</summary>
    [JsonPropertyName("expires_at")]
    public DateTimeOffset ExpiresAt { get; init; } = DateTimeOffset.UtcNow.AddMinutes(5);
}

/// <summary>A single LICK cryptographic signature over the envelope.</summary>
public sealed record EnvelopeSignature
{
    [JsonPropertyName("signer_id")]
    public required string SignerId { get; init; }

    [JsonPropertyName("lick_variant")]
    public required string LickVariant { get; init; }

    /// <summary>Base64-encoded LICK signature bytes.</summary>
    [JsonPropertyName("signature_b64")]
    public required string SignatureB64 { get; init; }

    /// <summary>The fields that were signed (canonical JSON of SovereignEnvelopeModel minus signatures[]).</summary>
    [JsonPropertyName("signed_fields_hash")]
    public required string SignedFieldsHash { get; init; }

    [JsonPropertyName("signed_at")]
    public DateTimeOffset SignedAt { get; init; } = DateTimeOffset.UtcNow;
}
