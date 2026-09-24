using System.ComponentModel.DataAnnotations;

namespace EternalDragon.Module.Models;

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
