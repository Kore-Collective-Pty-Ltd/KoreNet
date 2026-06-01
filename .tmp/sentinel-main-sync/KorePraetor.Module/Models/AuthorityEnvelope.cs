using System.Text.Json.Serialization;

namespace KorePraetor.Module.Models;

/// <summary>
/// LICK-signed authorisation envelope required for all privileged Praetor actions.
/// The envelope reference must match a Sentinel evidence record before LICK will sign.
/// Private keys NEVER stored here — signing is delegated to LICK service.
/// </summary>
public sealed record AuthorityEnvelope
{
    [JsonPropertyName("envelope_id")]
    public string EnvelopeId { get; init; } = Guid.NewGuid().ToString("D");

    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("actor")]
    public required string Actor { get; init; }

    [JsonPropertyName("intent")]
    public required string Intent { get; init; }

    [JsonPropertyName("evidence_refs")]
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];

    [JsonPropertyName("lick_variant")]
    public string LickVariant { get; init; } = "LICK_PRAETOR";

    /// <summary>Base64-encoded LICK signature over the canonical envelope fields.</summary>
    [JsonPropertyName("lick_signature_b64")]
    public string? LickSignatureB64 { get; init; }

    [JsonPropertyName("issued_at")]
    public DateTimeOffset IssuedAt { get; init; } = DateTimeOffset.UtcNow;

    [JsonPropertyName("expires_at")]
    public DateTimeOffset ExpiresAt { get; init; } = DateTimeOffset.UtcNow.AddMinutes(10);

    /// <summary>True if the envelope has been validated by LICK and Sentinel.</summary>
    [JsonPropertyName("is_validated")]
    public bool IsValidated { get; init; }
}

public sealed record DuressSignalRequest
{
    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("actor")]
    public required string Actor { get; init; }

    [JsonPropertyName("target_state")]
    public required DuressState TargetState { get; init; }

    [JsonPropertyName("authority_envelope")]
    public required AuthorityEnvelope AuthorityEnvelope { get; init; }

    [JsonPropertyName("reason")]
    public string? Reason { get; init; }
}

public sealed record PraetorStatus
{
    [JsonPropertyName("current_state")]
    public DuressState CurrentState { get; init; }

    [JsonPropertyName("last_transition_at")]
    public DateTimeOffset? LastTransitionAt { get; init; }

    [JsonPropertyName("last_actor")]
    public string? LastActor { get; init; }

    [JsonPropertyName("allowed_transitions")]
    public IReadOnlyList<DuressState> AllowedTransitions { get; init; } = [];

    [JsonPropertyName("sentinel_halt_active")]
    public bool SentinelHaltActive { get; init; }

    [JsonPropertyName("correlation_id")]
    public string? CorrelationId { get; init; }
}
