namespace KoreNet.AzureSql.Entities.Omega;

/// <summary>
/// A signed certification decision on the ledger (directive §6 Gate 8, §17).
/// </summary>
/// <remarks>
/// A CERTIFIED decision requires a seal and a signer different from the
/// implementer — enforced by table constraint, so no code path can write a
/// self-approved certification. MQSGA independence is expressed the same way:
/// the verifying party is not the party that built the thing.
/// </remarks>
public sealed class OmegaCertificationRecord
{
    public long RecordPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>CERTIFIED, REJECTED, SUSPENDED or REVOKED.</summary>
    public string Decision { get; set; } = null!;

    /// <summary>Authorised signer identity (KoreID / MQSGA). Never the implementer.</summary>
    public string DecidedBy { get; set; } = null!;

    /// <summary>Copy of the implementer identity the constraint compares against.</summary>
    public string ImplementedBy { get; set; } = null!;

    /// <summary>SHA-256 root over the evidence set the decision rested on.</summary>
    public string EvidenceRootSha256 { get; set; } = null!;

    /// <summary>The seal committing to this decision. Required for CERTIFIED.</summary>
    public long? SealPk { get; set; }

    /// <summary>Reassessment due no later than this, where the decision carries one.</summary>
    public DateTimeOffset? ReassessmentDue { get; set; }

    public DateTimeOffset DecidedAt { get; set; }
    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public OmegaCapability Capability { get; set; } = null!;
    public OmegaSeal? Seal { get; set; }
}

/// <summary>
/// The Harmonic Certification Seal — a cryptographic commitment to a
/// certification package (directive §12).
/// </summary>
/// <remarks>
/// The seal commits to capability identity, version, scope, required controls,
/// the evidence root, gate and test results, deployment identity, audit
/// findings, the decision, the signer and the timestamp. It proves the recorded
/// package has not been altered; it does not assert that the underlying
/// controls passed — that claim lives in the gate results, not the signature.
/// Where <see cref="AnchorReference"/> names Genesis Block 07, the commitment is
/// anchored to the chain rather than only to this store.
/// </remarks>
public sealed class OmegaSeal
{
    public long SealPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>Canonical JSON payload the digest and signature cover.</summary>
    public string Payload { get; set; } = null!;

    /// <summary>SHA-256 of <see cref="Payload"/>, lowercase hex.</summary>
    public string PayloadSha256 { get; set; } = null!;

    /// <summary>Base64 signature over <see cref="PayloadSha256"/>.</summary>
    public string Signature { get; set; } = null!;

    /// <summary>RS256, ES256 or HS256 — key always resolved from Key Vault/HSM.</summary>
    public string Algorithm { get; set; } = null!;

    /// <summary>Signer identity (KoreID / MQSGA / HSM key label).</summary>
    public string Signer { get; set; } = null!;

    /// <summary>Chain anchor — e.g. GB07:<block-hash>. Null when unanchored.</summary>
    public string? AnchorReference { get; set; }

    public DateTimeOffset IssuedAt { get; set; }
    public DateTimeOffset? ExpiresAt { get; set; }

    public string CorrelationId { get; set; } = null!;

    public OmegaCapability Capability { get; set; } = null!;
}
