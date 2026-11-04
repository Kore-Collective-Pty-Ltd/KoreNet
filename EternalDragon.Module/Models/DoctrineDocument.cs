using System.ComponentModel.DataAnnotations;

namespace EternalDragon.Module.Models;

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
