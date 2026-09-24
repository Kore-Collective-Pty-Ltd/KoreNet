using System.Text.Json.Serialization;

namespace KoreVeritas.Module.Models;

/// <summary>
/// Verifiable Narrative Object — public truth/proof emission.
/// Contains hashes, signatures, and non-sensitive claims only.
/// PII and financial amounts are NEVER included in the VNO payload.
/// </summary>
public sealed record VnoProof
{
    [JsonPropertyName("proof_id")]
    public string ProofId { get; init; } = Guid.NewGuid().ToString("D");

    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("proof_type")]
    public required VnoProofType ProofType { get; init; }

    [JsonPropertyName("subject_hash")]
    public required string SubjectHash { get; init; }

    [JsonPropertyName("claims")]
    public IReadOnlyDictionary<string, string> Claims { get; init; } = new Dictionary<string, string>();

    [JsonPropertyName("evidence_refs")]
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];

    [JsonPropertyName("signatures")]
    public IReadOnlyList<string> Signatures { get; init; } = [];

    [JsonPropertyName("omniview_drift_ok")]
    public bool OmniviewDriftOk { get; init; }

    [JsonPropertyName("emitted_at")]
    public DateTimeOffset EmittedAt { get; init; } = DateTimeOffset.UtcNow;

    [JsonPropertyName("source")]
    public required string Source { get; init; }
}

public enum VnoProofType
{
    /// <summary>Proof of settlement narrative — non-financial summary of settlement completion.</summary>
    SettlementNarrative,

    /// <summary>Divergence proof — evidence that OmniView drift exceeded threshold.</summary>
    DivergenceProof,

    /// <summary>Halt proof — signed attestation of Sentinel halt event.</summary>
    HaltProof,

    /// <summary>Authority attestation — Praetor-signed human authority assertion.</summary>
    AuthorityAttestation,

    /// <summary>Treaty proof — signed inter-sovereign treaty execution record.</summary>
    TreatyProof
}

public sealed record EmitProofRequest
{
    [JsonPropertyName("correlation_id")]
    public required string CorrelationId { get; init; }

    [JsonPropertyName("proof_type")]
    public required VnoProofType ProofType { get; init; }

    [JsonPropertyName("subject_hash")]
    public required string SubjectHash { get; init; }

    [JsonPropertyName("claims")]
    public IReadOnlyDictionary<string, string> Claims { get; init; } = new Dictionary<string, string>();

    [JsonPropertyName("evidence_refs")]
    public IReadOnlyList<string> EvidenceRefs { get; init; } = [];

    [JsonPropertyName("source")]
    public required string Source { get; init; }
}
