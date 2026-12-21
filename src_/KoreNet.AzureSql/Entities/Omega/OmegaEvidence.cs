using KoreNet.AzureSql.Entities.Evidence;

namespace KoreNet.AzureSql.Entities.Omega;

/// <summary>
/// A cryptographically verifiable evidence item attached to a capability
/// (directive §2.2).
/// </summary>
/// <remarks>
/// Every item carries provenance, timestamp, scope and a SHA-256 integrity
/// digest, mirroring the <see cref="EvidenceArtefact"/> contract. Where the
/// evidence itself lives in the evidence store, <see cref="ArtefactPk"/> links
/// to it; otherwise <see cref="Uri"/> names its external location.
/// <see cref="ExpiresAt"/> drives the <see cref="OmegaDriftType.EvidenceExpiry"/>
/// drift signal — certification decays when its evidence does.
/// </remarks>
public sealed class OmegaEvidenceItem
{
    public long EvidencePk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>One of <see cref="OmegaEvidenceType"/>.</summary>
    public string EvidenceType { get; set; } = null!;

    /// <summary>
    /// The dimension this evidence supports, or null where it is capability-wide.
    /// </summary>
    public string? Dimension { get; set; }

    /// <summary>One of <see cref="EvidenceProvenance"/>.</summary>
    public string Provenance { get; set; } = null!;

    /// <summary>SHA-256 of the evidence payload, lowercase hex. Always present.</summary>
    public string Sha256 { get; set; } = null!;

    /// <summary>Link into the evidence store where the artefact is held there.</summary>
    public long? ArtefactPk { get; set; }

    /// <summary>External location of the evidence (repo path, run URL, report id).</summary>
    public string? Uri { get; set; }

    /// <summary>What the evidence covers — subsystem, suite, environment.</summary>
    public string Scope { get; set; } = null!;

    /// <summary>Who or what produced the evidence. An unattributed item proves nothing.</summary>
    public string Producer { get; set; } = null!;

    /// <summary>Whether this evidence currently counts toward an assessment.</summary>
    public bool Valid { get; set; } = true;

    /// <summary>Retention policy tag — e.g. RETAIN_7Y, RELEASE_SCOPED.</summary>
    public string RetentionPolicy { get; set; } = null!;

    public DateTimeOffset IssuedAt { get; set; }
    public DateTimeOffset? ExpiresAt { get; set; }
    public DateTimeOffset RecordedAt { get; set; }

    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public OmegaCapability Capability { get; set; } = null!;
}
