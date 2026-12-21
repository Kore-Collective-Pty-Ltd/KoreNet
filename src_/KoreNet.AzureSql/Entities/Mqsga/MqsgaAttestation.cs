using KoreNet.AzureSql.Entities.Omega;

namespace KoreNet.AzureSql.Entities.Mqsga;

/// <summary>
/// The signed conclusion of an audit engagement — the MQSGA attestation
/// (directive §11, §12).
/// </summary>
/// <remarks>
/// The attestation commits to a canonical audit package: engagement, verdict,
/// reviewed-evidence digest list, findings, the capability's evidence root at
/// conclusion, the auditor and the timestamp. The signature proves the package
/// is unaltered; it does not assert the audited controls passed — that claim
/// lives in the verdict and the findings it commits to.
/// </remarks>
public sealed class MqsgaAttestation
{
    public long AttestationPk { get; set; }
    public long EngagementPk { get; set; }
    public long CapabilityPk { get; set; }

    /// <summary>One of <see cref="MqsgaVerdict"/>.</summary>
    public string Verdict { get; set; } = null!;

    /// <summary>Signing auditor identity. Never the implementer.</summary>
    public string Auditor { get; set; } = null!;

    /// <summary>Copy of the implementer identity the constraint compares against.</summary>
    public string ImplementedBy { get; set; } = null!;

    /// <summary>Canonical JSON audit package the digest and signature cover.</summary>
    public string Package { get; set; } = null!;

    /// <summary>SHA-256 of <see cref="Package"/>, lowercase hex. Doubles as the C16 evidence root.</summary>
    public string PackageSha256 { get; set; } = null!;

    /// <summary>Base64 signature over <see cref="PackageSha256"/>.</summary>
    public string Signature { get; set; } = null!;

    /// <summary>RS256, ES256 or HS256 — key resolved from Key Vault/HSM.</summary>
    public string Algorithm { get; set; } = null!;

    /// <summary>Chain anchor — e.g. GB07:&lt;block-hash&gt;. Null when unanchored.</summary>
    public string? AnchorReference { get; set; }

    public DateTimeOffset IssuedAt { get; set; }

    /// <summary>Reassessment due no later than this. Expiry raises drift.</summary>
    public DateTimeOffset? ExpiresAt { get; set; }

    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public MqsgaEngagement Engagement { get; set; } = null!;
    public OmegaCapability Capability { get; set; } = null!;
}
