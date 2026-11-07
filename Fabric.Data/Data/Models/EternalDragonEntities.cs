using System.ComponentModel.DataAnnotations;

namespace Fabric.Data.Data.Models;

/// <summary>
/// Represents a single immutable civilizational chronicle entry.
/// Once written, entries may never be deleted or modified — only superseded.
/// (Migrated from EternalDragon.Module's private store into the shared Fabric data layer.)
/// </summary>
public sealed class ChronicleEntry
{
    [Key]
    public Guid EntryId { get; init; } = Guid.NewGuid();

    [Required]
    public Guid CorrelationId { get; init; }

    [Required, MaxLength(64)]
    public string EntryType { get; init; } = default!;

    [Required, MaxLength(128)]
    public string Source { get; init; } = default!;

    [Required]
    public string PayloadJson { get; init; } = default!;

    [Required, MaxLength(512)]
    public string HmacSha256Signature { get; init; } = default!;

    [Required, MaxLength(1024)]
    public string CustodianSignature { get; init; } = default!;

    [Required, MaxLength(64)]
    public string CustodianId { get; init; } = default!;

    [Required]
    public DateTimeOffset RecordedAt { get; init; } = DateTimeOffset.UtcNow;

    public Guid? SupersededBy { get; private set; }

    [MaxLength(512)]
    public string? SupersessionReason { get; private set; }

    public DateTimeOffset? SupersededAt { get; private set; }

    private bool _isActive;
    public bool IsActive { get => _isActive; private set => _isActive = value; }

    public void Supersede(Guid successorId, string reason)
    {
        if (SupersededBy is not null)
            throw new InvalidOperationException($"Chronicle entry {EntryId} is already superseded.");
        if (string.IsNullOrWhiteSpace(reason))
            throw new ArgumentException("Supersession reason is required.", nameof(reason));

        SupersededBy = successorId;
        SupersessionReason = reason;
        SupersededAt = DateTimeOffset.UtcNow;
    }
}

/// <summary>
/// A versioned governance doctrine document, canonically signed by custodians.
/// Newer versions forward-point to their predecessor; no deletions.
/// </summary>
public sealed class DoctrineDocument
{
    [Key]
    public Guid DoctrineId { get; init; } = Guid.NewGuid();

    [Required, MaxLength(128)]
    public string DoctrineKey { get; init; } = default!;

    [Required]
    public int Version { get; init; }

    [Required, MaxLength(256)]
    public string Title { get; init; } = default!;

    [Required, MaxLength(64)]
    public string Scope { get; init; } = default!;

    /// <summary>RFC 8785 canonical JSON of the doctrine body.</summary>
    [Required]
    public string CanonicalJson { get; init; } = default!;

    [Required, MaxLength(1024)]
    public string Sha256Hash { get; init; } = default!;

    [Required, MaxLength(2048)]
    public string RsaPssCustodianSignature { get; init; } = default!;

    [Required, MaxLength(64)]
    public string SigningCustodianId { get; init; } = default!;

    [Required]
    public DateTimeOffset RatifiedAt { get; init; } = DateTimeOffset.UtcNow;

    public DateTimeOffset? ExpiresAt { get; init; }

    public Guid? PreviousVersionId { get; init; }

    [Required, MaxLength(32)]
    public string Status { get; init; } = "ACTIVE"; // ACTIVE | SUPERSEDED | WITHDRAWN

    public bool IsActive => Status == "ACTIVE" && (ExpiresAt is null || ExpiresAt > DateTimeOffset.UtcNow);
}

/// <summary>
/// A registered continuity custodian — responsible for doctrine signing and chronicle witnessing.
/// </summary>
public sealed class ContinuityCustodian
{
    [Key]
    public Guid CustodianId { get; init; } = Guid.NewGuid();

    [Required, MaxLength(256)]
    public string Name { get; init; } = default!;

    [Required, MaxLength(64)]
    public string Role { get; init; } = default!; // PRIMARY | SECONDARY | WITNESS

    [Required, MaxLength(128)]
    public string Jurisdiction { get; init; } = default!;

    /// <summary>RSA-PSS 4096-bit public key in PEM format.</summary>
    [Required]
    public string PublicKeyPem { get; init; } = default!;

    [Required, MaxLength(512)]
    public string CertificateThumbprint { get; init; } = default!;

    [Required]
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;

    public DateTimeOffset? RevokedAt { get; private set; }

    [MaxLength(512)]
    public string? RevocationReason { get; private set; }

    public bool IsActive => RevokedAt is null;

    public void Revoke(string reason)
    {
        if (RevokedAt is not null)
            throw new InvalidOperationException($"Custodian {CustodianId} is already revoked.");
        if (string.IsNullOrWhiteSpace(reason))
            throw new ArgumentException("Revocation reason is required.", nameof(reason));

        RevokedAt = DateTimeOffset.UtcNow;
        RevocationReason = reason;
    }
}
